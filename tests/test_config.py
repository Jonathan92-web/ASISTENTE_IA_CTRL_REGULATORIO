"""Pruebas mínimas de aislamiento y configuración del núcleo `normativo`."""

import sys

import pytest

import normativo
from normativo.config import Settings, cargar_configuracion


def test_nucleo_se_importa_sin_reflex() -> None:
    assert normativo.__version__ == "0.1.0"
    assert "reflex" not in sys.modules


def test_cargar_configuracion_sin_modelos_fijos(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in (
        "CROMA_API_KEY",
        "GEMINI_API_KEY",
        "GEMINI_MODEL_TRIAGE",
        "GEMINI_MODEL_ANALISIS",
        "GEMINI_MODEL_REDACCION",
        "SUPABASE_URL",
        "SUPABASE_ANON_KEY",
        "SUPABASE_SERVICE_ROLE_KEY",
    ):
        monkeypatch.delenv(var, raising=False)

    cfg = Settings(_env_file=None)
    assert cfg.croma_api_key is None
    assert cfg.gemini_api_key is None
    assert cfg.gemini_model_triage == ""
    assert cfg.gemini_model_analisis == ""
    assert cfg.gemini_model_redaccion == ""


def test_cargar_configuracion_lee_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CROMA_API_KEY", "croma-test-key")
    monkeypatch.setenv("GEMINI_MODEL_TRIAGE", "modelo-triage-test")
    monkeypatch.setenv("SUPABASE_URL", "https://ejemplo.supabase.co")

    cfg = cargar_configuracion()
    assert cfg.croma_api_key is not None
    assert cfg.croma_api_key.get_secret_value() == "croma-test-key"
    assert cfg.gemini_model_triage == "modelo-triage-test"
    assert cfg.supabase_url == "https://ejemplo.supabase.co"
