from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session, joinedload

from app.auth import get_current_user, get_current_user_optional, require_admin
from app.database import get_db
from app.models import Booking, User, Workout

router = APIRouter(prefix="/workouts", tags=["workouts"])
templates = Jinja2Templates(directory="templates")


def _is_admin(user: User | None) -> bool:
    return bool(user and user.role and user.role.name == "admin")


def _wants_json(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    return "application/json" in accept and "text/html" not in accept


@router.get("")
def workouts_list(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    workouts = db.query(Workout).order_by(Workout.id.asc()).all()
    if _wants_json(request):
        return [
            {
                "id": w.id,
                "title": w.title,
                "coach_name": w.coach_name,
                "schedule_time": w.schedule_time,
                "spots_total": w.spots_total,
                "spots_left": w.spots_left,
            }
            for w in workouts
        ]
    return templates.TemplateResponse(
        request,
        "workouts/list.html",
        {
            "workouts": workouts,
            "user": current_user,
            "is_admin": _is_admin(current_user),
        },
    )


@router.get("/new")
def new_workout_form(
    request: Request,
    current_user: User = Depends(require_admin),
):
    return templates.TemplateResponse(
        request,
        "workouts/form.html",
        {
            "workout": None,
            "user": current_user,
            "is_admin": True,
        },
    )


@router.post("")
def create_workout(
    request: Request,
    title: str = Form(...),
    coach_name: str = Form(...),
    schedule_time: str = Form(...),
    spots_total: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    if spots_total < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Количество мест должно быть больше 0",
        )

    workout = Workout(
        title=title.strip(),
        coach_name=coach_name.strip(),
        schedule_time=schedule_time.strip(),
        spots_total=spots_total,
        spots_left=spots_total,
        created_by=current_user.id,
    )
    db.add(workout)
    db.commit()
    db.refresh(workout)

    if _wants_json(request):
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content={"id": workout.id, "title": workout.title, "spots_left": workout.spots_left},
        )
    return RedirectResponse(url=f"/workouts/{workout.id}", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/{workout_id}")
def workout_detail(
    workout_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_current_user_optional),
):
    workout = (
        db.query(Workout)
        .options(joinedload(Workout.bookings).joinedload(Booking.user))
        .filter(Workout.id == workout_id)
        .first()
    )
    if not workout:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Тренировка не найдена")

    active_bookings = [b for b in workout.bookings if b.status == "active"]
    user_booking = None
    if current_user:
        user_booking = next(
            (b for b in active_bookings if b.user_id == current_user.id), None
        )

    if _wants_json(request):
        return {
            "id": workout.id,
            "title": workout.title,
            "coach_name": workout.coach_name,
            "schedule_time": workout.schedule_time,
            "spots_total": workout.spots_total,
            "spots_left": workout.spots_left,
            "active_bookings_count": len(active_bookings),
        }

    return templates.TemplateResponse(
        request,
        "workouts/detail.html",
        {
            "workout": workout,
            "user": current_user,
            "is_admin": _is_admin(current_user),
            "active_bookings": active_bookings,
            "user_booking": user_booking,
        },
    )


@router.get("/{workout_id}/edit")
def edit_workout_form(
    workout_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    workout = db.query(Workout).filter(Workout.id == workout_id).first()
    if not workout:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Тренировка не найдена")
    return templates.TemplateResponse(
        request,
        "workouts/form.html",
        {
            "workout": workout,
            "user": current_user,
            "is_admin": True,
        },
    )

@router.post("/{workout_id}/edit")
def update_workout(
    workout_id: int,
    request: Request,
    title: str = Form(...),
    coach_name: str = Form(...),
    schedule_time: str = Form(...),
    spots_total: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    _ = current_user
    workout = db.query(Workout).filter(Workout.id == workout_id).first()
    if not workout:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Тренировка не найдена")
    if spots_total < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Количество мест должно быть больше 0",
        )

    active_count = (
        db.query(Booking)
        .filter(Booking.workout_id == workout.id, Booking.status == "active")
        .count()
    )
    if spots_total < active_count:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Нельзя задать мест меньше числа активных записей ({active_count})",
        )

    workout.title = title.strip()
    workout.coach_name = coach_name.strip()
    workout.schedule_time = schedule_time.strip()
    workout.spots_total = spots_total
    workout.spots_left = spots_total - active_count
    db.commit()

    if _wants_json(request):
        return {"id": workout.id, "title": workout.title, "spots_left": workout.spots_left}
    return RedirectResponse(url=f"/workouts/{workout.id}", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{workout_id}/delete")
def delete_workout(
    workout_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    _ = current_user
    workout = db.query(Workout).filter(Workout.id == workout_id).first()
    if not workout:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Тренировка не найдена")

    db.delete(workout)
    db.commit()

    if _wants_json(request):
        return {"detail": "Тренировка удалена"}
    return RedirectResponse(url="/workouts", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{workout_id}/book")
def book_workout(
    workout_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    workout = db.query(Workout).filter(Workout.id == workout_id).first()
    if not workout:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Тренировка не найдена")

    existing_active = (
        db.query(Booking)
        .filter(
            Booking.user_id == current_user.id,
            Booking.workout_id == workout.id,
            Booking.status == "active",
        )
        .first()
    )
    if existing_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Вы уже записаны на эту тренировку",
        )

    if workout.spots_left <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Свободных мест не осталось",
        )

    booking = Booking(
        user_id=current_user.id,
        workout_id=workout.id,
        status="active",
    )
    workout.spots_left -= 1
    db.add(booking)
    db.commit()
    db.refresh(booking)

    if _wants_json(request):
        return JSONResponse(
            status_code=status.HTTP_201_CREATED,
            content={"booking_id": booking.id, "spots_left": workout.spots_left},
        )
    return RedirectResponse(url=f"/workouts/{workout.id}", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{workout_id}/cancel")
def cancel_booking(
    workout_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    workout = db.query(Workout).filter(Workout.id == workout_id).first()
    if not workout:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Тренировка не найдена")

    booking = (
        db.query(Booking)
        .filter(
            Booking.user_id == current_user.id,
            Booking.workout_id == workout.id,
            Booking.status == "active",
        )
        .first()
    )
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Активная запись на тренировку не найдена",
        )

    booking.status = "cancelled"
    if workout.spots_left < workout.spots_total:
        workout.spots_left += 1
    db.commit()

    if _wants_json(request):
        return {"booking_id": booking.id, "status": booking.status, "spots_left": workout.spots_left}
    return RedirectResponse(url=f"/workouts/{workout.id}", status_code=status.HTTP_303_SEE_OTHER)