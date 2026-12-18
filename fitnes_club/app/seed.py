import bcrypt

from app.database import Base, SessionLocal, engine
from app.models import Booking, Role, User, Workout


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def seed_data() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        roles_map: dict[str, Role] = {}
        for role_name in ("member", "admin"):
            role = db.query(Role).filter(Role.name == role_name).first()
            if not role:
                role = Role(name=role_name)
                db.add(role)
                db.flush()
            roles_map[role_name] = role

        admin_user = db.query(User).filter(User.username == "admin").first()
        if not admin_user:
            admin_user = User(
                username="admin",
                email="admin@fitnessclub.local",
                password_hash=hash_password("admin123"),
                role_id=roles_map["admin"].id,
            )
            db.add(admin_user)
            db.flush()

        member_user = db.query(User).filter(User.username == "member").first()
        if not member_user:
            member_user = User(
                username="member",
                email="member@fitnessclub.local",
                password_hash=hash_password("member123"),
                role_id=roles_map["member"].id,
            )
            db.add(member_user)
            db.flush()

        workouts_seed = [
            {
                "title": "Силовой тренинг Full Body",
                "coach_name": "Алексей Волков",
                "schedule_time": "Пн, 18:30",
                "spots_total": 12,
                "spots_left": 11,
                "created_by": admin_user.id,
            },
            {
                "title": "Функциональный тренинг",
                "coach_name": "Мария Соколова",
                "schedule_time": "Вт, 19:00",
                "spots_total": 15,
                "spots_left": 15,
                "created_by": admin_user.id,
            },
            {
                "title": "Растяжка и мобильность",
                "coach_name": "Екатерина Морозова",
                "schedule_time": "Ср, 17:30",
                "spots_total": 10,
                "spots_left": 10,
                "created_by": admin_user.id,
            },
        ]

        first_workout = None
        for item in workouts_seed:
            existing = db.query(Workout).filter(Workout.title == item["title"]).first()
            if not existing:
                existing = Workout(**item)
                db.add(existing)
                db.flush()
            if first_workout is None:
                first_workout = existing

        if first_workout is not None:
            existing_booking = (
                db.query(Booking)
                .filter(
                    Booking.user_id == member_user.id,
                    Booking.workout_id == first_workout.id,
                )
                .first()
            )
            if not existing_booking:
                db.add(
                    Booking(
                        user_id=member_user.id,
                        workout_id=first_workout.id,
                        status="active",
                    )
                )

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed_data()
    print("База данных успешно проинициализирована и заполнена тестовыми данными.")