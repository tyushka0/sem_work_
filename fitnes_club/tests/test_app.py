import io
import uuid
import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import Booking, Role, User, Workout
from app.auth import hash_password

client = TestClient(app)


@pytest.fixture
def db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def seed_test_users(db):
    tag = uuid.uuid4().hex[:8]
    admin_role = db.query(Role).filter(Role.name == "admin").first()
    member_role = db.query(Role).filter(Role.name == "member").first()
    if not admin_role:
        admin_role = Role(name="admin")
        db.add(admin_role)
        db.flush()
    if not member_role:
        member_role = Role(name="member")
        db.add(member_role)
        db.flush()

    admin_user = User(
        username=f"test_admin_{tag}",
        email=f"admin_{tag}@example.com",
        password_hash=hash_password("admin12345"),
        role_id=admin_role.id,
    )
    member_user = User(
        username=f"test_member_{tag}",
        email=f"member_{tag}@example.com",
        password_hash=hash_password("member12345"),
        role_id=member_role.id,
    )
    db.add_all([admin_user, member_user])
    db.commit()
    db.refresh(admin_user)
    db.refresh(member_user)

    yield {"admin": admin_user, "member": member_user}

    # Очистка тестовых данных после теста
    db.query(Booking).filter(
        Booking.user_id.in_([admin_user.id, member_user.id])
    ).delete(synchronize_session=False)
    db.query(Workout).filter(Workout.created_by == admin_user.id).delete(
        synchronize_session=False
    )
    db.query(User).filter(User.id.in_([admin_user.id, member_user.id])).delete(
        synchronize_session=False
    )
    db.commit()


def login_client(username: str, password: str) -> TestClient:
    c = TestClient(app)
    resp = c.post(
        "/login",
        data={"username": username, "password": password},
        headers={"Accept": "application/json"},
    )
    assert resp.status_code == 200
    return c


def test_home_and_workouts_list():
    r_home = client.get("/")
    assert r_home.status_code == 200

    r_list = client.get("/workouts", headers={"Accept": "application/json"})
    assert r_list.status_code == 200
    assert isinstance(r_list.json(), list)


def test_rbac_admin_required(seed_test_users):
    member = seed_test_users["member"]
    member_client = login_client(member.username, "member12345")

    # Обычный участник не может создать тренировку или открыть импорт
    r_create = member_client.post(
        "/workouts",
        data={
            "title": "Запрещённая тренировка",
            "coach_name": "Тренер",
            "schedule_time": "Пт, 18:00",
            "spots_total": 10,
        },
        headers={"Accept": "application/json"},
    )
    assert r_create.status_code == 403

    r_import = member_client.get("/workouts/import", headers={"Accept": "application/json"})
    assert r_import.status_code == 403


def test_workout_crud_booking_and_csv_import(seed_test_users, db):
    admin = seed_test_users["admin"]
    member = seed_test_users["member"]

    admin_client = login_client(admin.username, "admin12345")
    member_client = login_client(member.username, "member12345")

    # 1. Админ создаёт тренировку
    r_create = admin_client.post(
        "/workouts",
        data={
            "title": "Тестовый кроссфит",
            "coach_name": "Иван Петров",
            "schedule_time": "Чт, 19:00",
            "spots_total": 2,
        },
        headers={"Accept": "application/json"},
    )
    assert r_create.status_code == 201
    workout_id = r_create.json()["id"]
    assert r_create.json()["spots_left"] == 2

    # 2. Участник записывается на тренировку (spots_left: 2 -> 1)
    r_book = member_client.post(
        f"/workouts/{workout_id}/book",
        headers={"Accept": "application/json"},
    )
    assert r_book.status_code == 201
    assert r_book.json()["spots_left"] == 1

    # Повторная запись тем же пользователем запрещена (400)
    r_dup = member_client.post(
        f"/workouts/{workout_id}/book",
        headers={"Accept": "application/json"},
    )
    assert r_dup.status_code == 400

    # 3. Участник отменяет запись (spots_left: 1 -> 2)
    r_cancel = member_client.post(
        f"/workouts/{workout_id}/cancel",
        headers={"Accept": "application/json"},
    )
    assert r_cancel.status_code == 200
    assert r_cancel.json()["spots_left"] == 2

    # 4. Импорт CSV через админа
    csv_content = (
        "title,coach_name,schedule_time,spots_total\n"
        "CSV Пилатес,Ольга Смирнова,Сб 11:00,8\n"
    ).encode("utf-8")
    r_imp = admin_client.post(
        "/workouts/import",
        files={"file": ("workouts.csv", io.BytesIO(csv_content), "text/csv")},
    )
    assert r_imp.status_code == 200
    assert "1" in r_imp.text

    # 5. Удаление созданной тренировки админом
    r_del = admin_client.post(
        f"/workouts/{workout_id}/delete",
        headers={"Accept": "application/json"},
    )
    assert r_del.status_code == 200