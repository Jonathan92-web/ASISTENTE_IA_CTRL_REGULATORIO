"""Configuración del núcleo normativo cargada desde variables de entorno."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Parámetros de entorno para fuentes, IA y persistencia."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    croma_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    gemini_model_triage: str = ""
    gemini_model_analisis: str = ""
    gemini_model_redaccion: str = ""
    supabase_url: str = ""
    supabase_anon_key: SecretStr | None = None
    supabase_service_role_key: SecretStr | None = None


def cargar_configuracion() -> Settings:
    """Construye una instancia limpia de configuración desde entorno y `.env`."""
    return Settings()
