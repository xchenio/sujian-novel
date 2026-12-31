from datetime import datetime
from pydantic import BaseModel, EmailStr, Field

from app.models.enums import UserRole, VerificationPurpose


class SendCodeRequest(BaseModel):
    email: EmailStr
    purpose: VerificationPurpose = VerificationPurpose.REGISTER
    captcha_token: str | None = Field(default=None, max_length=2048)
    captcha_answer: str | None = Field(default=None, max_length=32)
    website: str | None = Field(default=None, max_length=200)


class SendCodeResponse(BaseModel):
    message: str
    dev_code: str | None = None  # Only returned when EMAIL_DEV_MODE=true & SMTP unconfigured


class RegisterRequest(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=4, max_length=10)
    password: str = Field(..., min_length=8, max_length=100)
    nickname: str = Field(..., min_length=1, max_length=40)
    website: str | None = Field(default=None, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=100)


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    code: str = Field(..., min_length=4, max_length=10)
    new_password: str = Field(..., min_length=8, max_length=100)


class ProfileUpdateRequest(BaseModel):
    nickname: str | None = Field(default=None, min_length=1, max_length=40)
    bio: str | None = Field(default=None, max_length=300)
    avatar_url: str | None = Field(default=None, max_length=500)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=100)
    new_password: str = Field(..., min_length=8, max_length=100)


class ChangeEmailSendCodeRequest(BaseModel):
    new_email: EmailStr
    current_password: str = Field(..., min_length=1, max_length=100)


class ChangeEmailConfirmRequest(BaseModel):
    new_email: EmailStr
    code: str = Field(..., min_length=4, max_length=10)
    current_password: str = Field(..., min_length=1, max_length=100)


class UserSessionOut(BaseModel):
    id: int
    user_agent: str | None = None
    ip_address: str | None = None
    created_at: datetime
    expires_at: datetime
    is_current: bool = False


class UserBrief(BaseModel):
    id: int
    nickname: str
    avatar_url: str | None = None
    bio: str | None = None
    role: UserRole

    model_config = {"from_attributes": True}


class UserMe(UserBrief):
    email: str
    is_active: bool
    email_verified_at: datetime | None = None
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserMe
