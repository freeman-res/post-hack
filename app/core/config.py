import json
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    ENVIRONMENT: str = "development"
    UPLOAD_DIR: str = "./uploads/photos"
    AI_BASE_URL: str | None = None
    AI_MODEL: str | None = None
    AI_API_KEY: str | None = None
    AI_TIMEOUT_SECONDS: float = 30
    # CORS: разрешённые origin из переменной окружения ALLOWED_ORIGINS.
    # Поддерживаются JSON-массив (["http://a", "http://b"]), строка через запятую
    # и одиночный origin. По умолчанию — фронтенд на http://localhost:3000.
    # Аннотация object нужна, чтобы pydantic-settings не пытался строго
    # JSON-декодировать значение из env до попадания в валидатор.
    ALLOWED_ORIGINS: object = ["http://localhost:3000"]

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def _parse_allowed_origins(cls, v):
        if isinstance(v, str):
            v = v.strip()
            if not v:
                return ["http://localhost:3000"]
            if v.startswith("["):
                try:
                    return json.loads(v)
                except json.JSONDecodeError:
                    pass
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        if isinstance(v, (list, tuple)):
            return [str(origin).strip() for origin in v if str(origin).strip()]
        return v

    @property
    def allowed_origins_list(self) -> List[str]:
        """Нормализованный список origin для CORSMiddleware."""
        v = self.ALLOWED_ORIGINS
        if isinstance(v, str):
            return [x.strip() for x in v.split(",") if x.strip()]
        return list(v) if isinstance(v, (list, tuple)) else [v]

    class Config:
        env_file = ".env"
        extra = "ignore"  # .env.example also documents PostgreSQL container variables


settings = Settings()
