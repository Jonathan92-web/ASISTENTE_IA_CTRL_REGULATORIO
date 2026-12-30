"""Configuración del núcleo normativo cargada desde variables de entorno."""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# Tabla de referencia de tarifas Gemini (USD por 1M tokens: entrada, salida).
# Solo para cálculo de costos; NUNCA se usa para elegir un modelo por defecto.
TARIFAS_GEMINI_USD_POR_MILLON: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-helium": (1.50, 7.50),
    "gemini-4-neon": (3.00, 15.00),
    "gemini-4-carbon": (4.00, 20.00),
}

_NIVELES_THINKING_VALIDOS: frozenset[str] = frozenset(
    {"minimal", "low", "medium", "high", "xhigh"}
)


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
    gemini_max_usd_mes: float = 10.0
    gemini_thinking_triage: str = "low"
    gemini_thinking_analisis: str = "medium"
    gemini_thinking_redaccion: str = "medium"
    gemini_tarifa_default_entrada_usd_1m: float = 1.50
    gemini_tarifa_default_salida_usd_1m: float = 7.50
    gemini_tarifas_extra: dict[str, tuple[float, float]] = Field(default_factory=dict)
    supabase_url: str = ""
    supabase_anon_key: SecretStr | None = None
    supabase_service_role_key: SecretStr | None = None
    app_base_url: str = "http://localhost:3000"

    def obtener_modelo_por_rol(self, rol: str) -> str:
        """Devuelve el identificador de modelo configurado para el rol dado."""
        mapa = {
            "triage": ("GEMINI_MODEL_TRIAGE", self.gemini_model_triage),
            "analisis": ("GEMINI_MODEL_ANALISIS", self.gemini_model_analisis),
            "redaccion": ("GEMINI_MODEL_REDACCION", self.gemini_model_redaccion),
        }
        rol_norm = rol.strip().lower()
        if rol_norm not in mapa:
            raise ValueError(f"Rol de IA no soportado: {rol!r}.")
        env_var, valor = mapa[rol_norm]
        modelo = valor.strip()
        if not modelo:
            raise ValueError(
                f"Falta configurar la variable de entorno {env_var} para el rol '{rol_norm}'."
            )
        return modelo

    def obtener_thinking_por_rol(self, rol: str) -> str:
        """Devuelve y valida el nivel de thinking configurado para el rol dado."""
        mapa = {
            "triage": self.gemini_thinking_triage,
            "analisis": self.gemini_thinking_analisis,
            "redaccion": self.gemini_thinking_redaccion,
        }
        rol_norm = rol.strip().lower()
        if rol_norm not in mapa:
            raise ValueError(f"Rol de IA no soportado: {rol!r}.")
        nivel = mapa[rol_norm].strip().lower()
        if nivel not in _NIVELES_THINKING_VALIDOS:
            validos = ", ".join(sorted(_NIVELES_THINKING_VALIDOS))
            raise ValueError(
                f"Nivel de thinking inválido para '{rol_norm}': {nivel!r}. "
                f"Valores permitidos: {validos}."
            )
        return nivel

    def obtener_tarifa_modelo(self, modelo: str) -> tuple[float, float]:
        """Retorna (usd_entrada_1m, usd_salida_1m) para un modelo Gemini."""
        nombre = modelo.strip().lower().removeprefix("models/")
        if not nombre:
            return (
                self.gemini_tarifa_default_entrada_usd_1m,
                self.gemini_tarifa_default_salida_usd_1m,
            )

        extras_norm = {
            k.strip().lower().removeprefix("models/"): v
            for k, v in self.gemini_tarifas_extra.items()
        }
        for tabla in (extras_norm, TARIFAS_GEMINI_USD_POR_MILLON):
            if nombre in tabla:
                return tabla[nombre]
            for clave, tarifa in tabla.items():
                if nombre.startswith(clave):
                    return tarifa

        return (
            self.gemini_tarifa_default_entrada_usd_1m,
            self.gemini_tarifa_default_salida_usd_1m,
        )

    def calcular_costo_usd(
        self, modelo: str, tokens_entrada: int, tokens_salida: int
    ) -> float:
        """Calcula el costo estimado en USD redondeado a 6 decimales."""
        tarifa_entrada, tarifa_salida = self.obtener_tarifa_modelo(modelo)
        costo = (
            (max(tokens_entrada, 0) / 1_000_000) * tarifa_entrada
            + (max(tokens_salida, 0) / 1_000_000) * tarifa_salida
        )
        return round(costo, 6)


def cargar_configuracion() -> Settings:
    """Construye una instancia limpia de configuración desde entorno y `.env`."""
    return Settings()
