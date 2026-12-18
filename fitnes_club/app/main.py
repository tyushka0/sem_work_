from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.auth import get_current_user_optional
from app.models import User
from app.routers import auth_routes, import_routes, workout_routes
app = FastAPI(title="Фитнес-клуб: учёт тренировок и бронирование")

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    accept = request.headers.get("accept", "")
    wants_html = "text/html" in accept and "application/json" not in accept
    if exc.status_code == status.HTTP_401_UNAUTHORIZED and wants_html:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/")
def home(
    request: Request,
    current_user: User | None = Depends(get_current_user_optional),
):
    is_admin = bool(current_user and current_user.role and current_user.role.name == "admin")
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "user": current_user,
            "is_admin": is_admin,
        },
    )


@app.get("/login")
def login_page(
    request: Request,
    current_user: User | None = Depends(get_current_user_optional),
):
    if current_user:
        return RedirectResponse(url="/workouts", status_code=status.HTTP_303_SEE_OTHER)
    return templates.TemplateResponse(
        request,
        "login.html",
        {
            "error": request.query_params.get("error"),
        },
    )


@app.get("/register")
def register_page(
    request: Request,
    current_user: User | None = Depends(get_current_user_optional),
):
    if current_user:
        return RedirectResponse(url="/workouts", status_code=status.HTTP_303_SEE_OTHER)
    return templates.TemplateResponse(
        request,
        "register.html",
        {
            "error": request.query_params.get("error"),
        },
    )


app.include_router(auth_routes.router)
app.include_router(import_routes.router)
app.include_router(workout_routes.router)