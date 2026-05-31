"""Orders service settings."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg2://orders:orders@localhost:5432/orders"
    secret_key: str = "change-me-in-production"
    algorithm: str = "HS256"
    payments_url: str = "http://payments:8000"
    rabbitmq_host: str = "rabbitmq"
    rabbitmq_port: int = 5672
    rabbitmq_user: str = "guest"
    rabbitmq_password: str = "guest"
    rabbitmq_vhost: str = "/"


settings = Settings()
