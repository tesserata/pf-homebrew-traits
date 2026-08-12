from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(
        env_file="../.env",
        env_ignore_empty=True,
        extra="ignore",
    )

    PROJECT_NAME: str = "Trait builder"
    DEBUG: bool = False

    TRAITS_FILE: Path = Path(__file__).resolve().parent / "traits.json"

    STARTING_POOL: int = 0
    ENFORCE_BUDGET: bool = False
    MAX_DISADVANTAGE_GAIN: int | None = 10


def get_config() -> Config:
    return Config()
