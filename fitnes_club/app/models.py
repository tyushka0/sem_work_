from sqlalchemy import Column, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from app.database import Base


class Role(Base):
    __tablename__ = "roles"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(50), unique=True, nullable=False)

    users = relationship("User", back_populates="role")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(80), unique=True, nullable=False, index=True)
    email = Column(String(120), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role_id = Column(Integer, ForeignKey("roles.id"), nullable=False)

    role = relationship("Role", back_populates="users")
    created_workouts = relationship(
        "Workout", back_populates="creator", foreign_keys="Workout.created_by"
    )
    bookings = relationship("Booking", back_populates="user", cascade="all, delete-orphan")


class Workout(Base):
    __tablename__ = "workouts"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(150), nullable=False)
    coach_name = Column(String(120), nullable=False)
    schedule_time = Column(String(100), nullable=False)
    spots_total = Column(Integer, nullable=False)
    spots_left = Column(Integer, nullable=False)
    created_by = Column(Integer, ForeignKey("users.id"), nullable=False)

    creator = relationship(
        "User", back_populates="created_workouts", foreign_keys=[created_by]
    )
    bookings = relationship(
        "Booking", back_populates="workout", cascade="all, delete-orphan"
    )


class Booking(Base):
    __tablename__ = "bookings"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    workout_id = Column(Integer, ForeignKey("workouts.id"), nullable=False)
    status = Column(String(30), nullable=False, default="active")

    user = relationship("User", back_populates="bookings")
    workout = relationship("Workout", back_populates="bookings")