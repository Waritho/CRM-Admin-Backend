from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    ADMIN_EMAIL: str
    ADMIN_PASSWORD: str
    CLIENT_APP_URL: str = "http://localhost:5173"
    
    # AWS S3 Settings
    AWS_ACCESS_KEY_ID: Optional[str] = None
    AWS_SECRET_ACCESS_KEY: Optional[str] = None
    AWS_REGION_NAME: Optional[str] = None
    AWS_S3_BUCKET_NAME: Optional[str] = None
    S3_PRESIGNED_URL_EXPIRY_SECONDS: int = 1200 # 20 minutes

    class Config:
        env_file = ".env"


settings = Settings()
