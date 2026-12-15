from pydantic import BaseModel, Field, ConfigDict

class ProfileUpdate(BaseModel):
    education: str | None = None
    graduation_year: int | None = Field(default=None, ge=2000, le=2100)
    interests: str | None = None
    career_goal: str | None = None
    bio: str | None = None

class ProfileOut(ProfileUpdate):
    id: int
    user_id: int
    model_config = ConfigDict(from_attributes=True)
