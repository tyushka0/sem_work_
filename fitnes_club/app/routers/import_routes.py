import csv
import io
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.auth import require_admin
from app.database import get_db
from app.models import User, Workout

router = APIRouter(prefix="/workouts/import", tags=["import"])
templates = Jinja2Templates(directory="templates")


@router.get("")
def import_page(
    request: Request,
    current_user: User = Depends(require_admin),
):
    return templates.TemplateResponse(
        request,
        "workouts/import.html",
        {
            "user": current_user,
            "is_admin": True,
            "imported_count": None,
            "errors": [],
        },
    )

@router.post("")
async def import_workouts_csv(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    raw_bytes = await file.read()
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Файл должен быть в кодировке UTF-8",
        )

    sample = text[:1024]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)

    imported_count = 0
    errors: list[str] = []

    for idx, row in enumerate(reader, start=2):
        title = (row.get("title") or "").strip()
        coach_name = (row.get("coach_name") or "").strip()
        schedule_time = (row.get("schedule_time") or "").strip()
        spots_raw = (row.get("spots_total") or "").strip()

        if not title or not coach_name or not schedule_time:
            errors.append(f"Строка {idx}: не заполнены обязательные поля")
            continue

        try:
            spots_total = int(spots_raw)
            if spots_total < 1:
                raise ValueError
        except ValueError:
            errors.append(f"Строка {idx}: некорректное число мест '{spots_raw}'")
            continue

        workout = Workout(
            title=title,
            coach_name=coach_name,
            schedule_time=schedule_time,
            spots_total=spots_total,
            spots_left=spots_total,
            created_by=current_user.id,
        )
        db.add(workout)
        imported_count += 1

    db.commit()

    return templates.TemplateResponse(
        request,
        "workouts/import.html",
        {
            "user": current_user,
            "is_admin": True,
            "imported_count": imported_count,
            "errors": errors,
        },
    )