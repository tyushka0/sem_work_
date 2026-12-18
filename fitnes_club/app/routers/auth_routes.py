from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.orm import Session, joinedload

from app.auth import (
    SESSION_COOKIE_NAME,
    create_session_token,
    get_current_user_optional,
    hash_password,
    verify_password,
)
from app.database import get_db
from app.models import Role, User

router = APIRouter(tags=["auth"])


def _wants_json(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    content_type = request.headers.get("content-type", "")
    return "application/json" in content_type or (
        "application/json" in accept and "text/html" not in accept
    )


@router.post("/register")
async def register(
    request: Request,
    db: Session = Depends(get_db),
    username: str = Form(default=""),
    email: str = Form(default=""),
    password: str = Form(default=""),
):
    if not username and "application/json" in request.headers.get("content-type", ""):
        payload = await request.json()
        username = str(payload.get("username", "")).strip()
        email = str(payload.get("email", "")).strip()
        password = str(payload.get("password", ""))
    else:
        username = username.strip()
        email = email.strip()

    if len(username) < 3 or len(email) < 5 or len(password) < 6:
        detail = "Проверьте поля: логин от 3 символов, email от 5, пароль от 6 символов"
        if _wants_json(request):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)
        return RedirectResponse(url="/register?error=validation", status_code=status.HTTP_303_SEE_OTHER)

    existing = (
        db.query(User)
        .filter((User.username == username) | (User.email == email))
        .first()
    )
    if existing:
        detail = "Пользователь с таким логином или email уже существует"
        if _wants_json(request):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)
        return RedirectResponse(url="/register?error=exists", status_code=status.HTTP_303_SEE_OTHER)

    member_role = db.query(Role).filter(Role.name == "member").first()
    if not member_role:
        member_role = Role(name="member")
        db.add(member_role)
        db.flush()

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
        role_id=member_role.id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_session_token(user.id)
    if _wants_json(request):
        resp = JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content={"id": user.id, "username": user.username, "role": "member"},
        )
    else:
        resp = RedirectResponse(url="/workouts", status_code=status.HTTP_303_SEE_OTHER)

    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
    )
    return resp


@router.post("/login")
async def login(
    request: Request,
    db: Session = Depends(get_db),
    username: str = Form(default=""),
    password: str = Form(default=""),
):
    if not username and "application/json" in request.headers.get("content-type", ""):
        payload = await request.json()
        username = str(payload.get("username", "")).strip()
        password = str(payload.get("password", ""))
    else:
        username = username.strip()

    user = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.username == username)
        .first()
    )
    if not user or not verify_password(password, user.password_hash):
        if _wants_json(request):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Неверный логин или пароль",
            )
        return RedirectResponse(url="/login?error=invalid", status_code=status.HTTP_303_SEE_OTHER)

    token = create_session_token(user.id)
    if _wants_json(request):
        resp = JSONResponse(
            content={
                "id": user.id,
                "username": user.username,
                "role": user.role.name if user.role else "member",
            }
        )
    else:
        resp = RedirectResponse(url="/workouts", status_code=status.HTTP_303_SEE_OTHER)

    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
    )
    return resp


@router.post("/logout")
@router.get("/logout")
def logout(request: Request, current_user=Depends(get_current_user_optional)):
    _ = current_user
    if _wants_json(request):
        resp = JSONResponse(content={"detail": "Выход выполнен"})
    else:
        resp = RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie(SESSION_COOKIE_NAME)
    return resp