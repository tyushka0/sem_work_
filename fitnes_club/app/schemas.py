from typing import Optional
from pydantic import BaseModel, Field


class UserRegister(BaseModel):
    username: str = Field(..., min_length=3, max_length=80)
    email: str = Field(..., min_length=5, max_length=120)
    password: str = Field(..., min_length=6, max_length=128)


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: int
    username: str
    email: str
    role_name: str

    model_config = {"from_attributes": True}


class WorkoutCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=150)
    coach_name: str = Field(..., min_length=2, max_length=120)
    schedule_time: str = Field(..., min_length=2, max_length=100)
    spots_total: int = Field(..., ge=1, le=200)


class WorkoutUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=150)
    coach_name: Optional[str] = Field(None, min_length=2, max_length=120)
    schedule_time: Optional[str] = Field(None, min_length=2, max_length=100)
    spots_total: Optional[int] = Field(None, ge=1, le=200)


class WorkoutResponse(BaseModel):
    id: int
    title: str
    coach_name: str
    schedule_time: str
    spots_total: int
    spots_left: int
    created_by: int

    model_config = {"from_attributes": True}


class BookingResponse(BaseModel):
    id: int
    user_id: int
    workout_id: int
    status: str

    model_config = {"from_attributes": True}