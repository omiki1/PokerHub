"""进出接口的数据形状。Pydantic 会在进函数之前检查类型和范围。"""

from pydantic import BaseModel, Field, field_validator


class AuthIn(BaseModel):
    username: str = Field(min_length=3, max_length=16)
    password: str = Field(min_length=4, max_length=32)

    @field_validator("username")
    @classmethod
    def username_chars(cls, value: str) -> str:
        allowed = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_")
        if any(ch not in allowed for ch in value):
            raise ValueError("用户名只能用字母、数字和下划线")
        return value


class ProfileIn(BaseModel):
    nickname: str = Field(min_length=1, max_length=16)


class UserOut(BaseModel):
    id: int
    username: str
    nickname: str
    wins: int
    losses: int


class LoginOut(BaseModel):
    token: str
    user: UserOut
