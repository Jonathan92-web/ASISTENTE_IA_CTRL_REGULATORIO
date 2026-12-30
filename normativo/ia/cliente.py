"""Cliente unificado para Gemini (`google-genai`) con control de presupuesto y trazabilidad.

Este es el ÚNICO módulo del proyecto autorizado para importar `google.genai`.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any, Generic, Protocol, TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ConfigDict, ValidationError

from normativo.config import Settings, cargar_configuracion
from normativo.ia.esquemas import (
    EtapaIA,
    ResultadoAnalisis,
    ResultadoRedaccion,
    ResultadoTriage,
)

T = TypeVar("T", bound=BaseModel)


class PresupuestoIAAgotadoError(RuntimeError):
    """Se alcanzó o superó el tope mensual de gasto de IA configurado."""


class ErrorValidacionIA(RuntimeError):
    """La salida del modelo no cumplió el esquema Pydantic tras los reintentos."""


class ConfiguracionIAModeloError(ValueError):
    """Falta o es inválido el modelo, la API key o el nivel de thinking configurado."""


class InvocacionIAResultado(BaseModel, Generic[T]):
    """Metadatos y payload validado de una invocación estructurada a IA."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    resultado: T
    modelo: str
    etapa: EtapaIA
    prompt_version: str
    tokens_entrada: int
    tokens_salida: int
    tokens_pensamiento: int
    tokens_cache: int
    costo_usd: float
    analisis_ia_id: str | None = None
    version: int | None = None
    intentos: int = 1


class ClienteIA(Protocol):
    """Interfaz abstracta para proveedores de IA con salida estructurada."""

    def invocar_estructurado(
        self,
        *,
        etapa: EtapaIA,
        esquema: type[T],
        system_instruction: str,
        contenido: str,
        documento_id: str | None = None,
        proyecto_ley_id: str | None = None,
        sb_client: Any | None = None,
        adjuntos: Sequence[tuple[bytes, str]] | None = None,
        prompt_version: str = "v1",
        modelo: str | None = None,
        thinking_level: str | None = None,
        ahora: datetime | None = None,
    ) -> InvocacionIAResultado[T]: ...


def consultar_gasto_mensual_usd(
    sb_client: Any,
    *,
    ahora: datetime | None = None,
) -> float:
    """Suma `analisis_ia.costo_usd` desde el primer instante del mes actual (UTC)."""
    referencia = (ahora or datetime.now(UTC)).astimezone(UTC)
    inicio_mes = datetime(referencia.year, referencia.month, 1, tzinfo=UTC).isoformat()

    respuesta = (
        sb_client.table("analisis_ia")
        .select("costo_usd, created_at")
        .gte("created_at", inicio_mes)
        .execute()
    )
    filas = getattr(respuesta, "data", None) or []
    total = sum(float(fila.get("costo_usd") or 0.0) for fila in filas)
    return round(total, 6)


def verificar_cortacircuitos(
    sb_client: Any | None,
    settings: Settings,
    *,
    ahora: datetime | None = None,
) -> float:
    """Verifica que el gasto mensual UTC no alcance `settings.gemini_max_usd_mes`."""
    if sb_client is None:
        return 0.0

    gasto = consultar_gasto_mensual_usd(sb_client, ahora=ahora)
    if gasto >= settings.gemini_max_usd_mes:
        raise PresupuestoIAAgotadoError(
            f"Gasto mensual IA (${gasto:.4f} USD) alcanzó el tope configurado "
            f"(${settings.gemini_max_usd_mes:.4f} USD)."
        )
    return gasto


def persistir_analisis_ia(
    sb_client: Any,
    *,
    etapa: EtapaIA,
    modelo: str,
    prompt_version: str,
    resultado: BaseModel,
    tokens_entrada: int,
    tokens_salida: int,
    costo_usd: float,
    documento_id: str | None = None,
    proyecto_ley_id: str | None = None,
) -> tuple[str, int]:
    """Inserta una fila inmutable y versionada secuencialmente en `analisis_ia`."""
    if documento_id is None and proyecto_ley_id is None:
        raise ValueError("Se requiere 'documento_id' o 'proyecto_ley_id' para persistir análisis.")

    consulta = sb_client.table("analisis_ia").select("version").eq("etapa", etapa.value)
    if documento_id is not None:
        consulta = consulta.eq("documento_id", documento_id)
    else:
        consulta = consulta.eq("proyecto_ley_id", proyecto_ley_id)

    respuesta_previa = consulta.execute()
    filas_previas = getattr(respuesta_previa, "data", None) or []
    siguiente_version = max((int(f.get("version") or 0) for f in filas_previas), default=0) + 1

    payload: dict[str, Any] = {
        "etapa": etapa.value,
        "version": siguiente_version,
        "modelo": modelo,
        "prompt_version": prompt_version,
        "tokens_entrada": tokens_entrada,
        "tokens_salida": tokens_salida,
        "costo_usd": costo_usd,
    }
    if etapa == EtapaIA.triage and isinstance(resultado, ResultadoTriage):
        payload.update(
            {
                "triage_decision": resultado.decision.value,
                "triage_categoria": (
                    resultado.categoria.value if resultado.categoria is not None else None
                ),
                "triage_motivo": resultado.motivo,
                "triage_confianza": round(float(resultado.confianza), 2),
                "acto_particular": resultado.acto_particular,
            }
        )
    elif etapa == EtapaIA.analisis and isinstance(resultado, ResultadoAnalisis):
        payload.update(
            {
                "relevancia": resultado.relevancia.value,
                "proposito": resultado.proposito,
                "motivacion": resultado.motivacion,
                "servicio": resultado.servicio.value,
                "actividad": resultado.actividad.value,
                "efecto": resultado.efecto.value,
                "normas_afectadas": [
                    norma.model_dump(mode="json") for norma in resultado.normas_afectadas
                ],
                "acciones": [accion.model_dump(mode="json") for accion in resultado.acciones],
                "highlights_raw": (
                    resultado.highlights_raw or resultado.highlights.a_texto_plano()
                ),
                "highlights": resultado.highlights.model_dump(mode="json"),
                "pestana_destino": resultado.pestana_destino.value,
                "acto_particular": resultado.acto_particular,
                "titulo": resultado.titulo,
                "titulo_boletin": resultado.titulo_boletin,
                "que_implica": resultado.que_implica,
                "candidato_producto_final": resultado.candidato_producto_final,
            }
        )
    elif etapa == EtapaIA.redaccion and isinstance(resultado, ResultadoRedaccion):
        payload.update(
            {
                "titulo_boletin": resultado.titulo_sugerido,
                "texto_redaccion": resultado.texto_redaccion,
                "que_implica": resultado.que_implica,
            }
        )

    if documento_id is not None:
        payload["documento_id"] = documento_id
    if proyecto_ley_id is not None:
        payload["proyecto_ley_id"] = proyecto_ley_id

    insert_resp = sb_client.table("analisis_ia").insert(payload).execute()
    insertadas = getattr(insert_resp, "data", None) or []
    analisis_id = str(insertadas[0].get("id")) if insertadas else ""
    return analisis_id, siguiente_version


def _resolver_thinking_level(nivel: str) -> types.ThinkingLevel:
    clave = nivel.strip().upper()
    try:
        return types.ThinkingLevel[clave]
    except KeyError as exc:
        validos = ", ".join(m.name.lower() for m in types.ThinkingLevel)
        raise ConfiguracionIAModeloError(
            f"Nivel de thinking inválido: {nivel!r}. Valores permitidos: {validos}."
        ) from exc


def _extraer_uso_tokens(respuesta: Any) -> tuple[int, int, int, int]:
    uso = getattr(respuesta, "usage_metadata", None)
    if uso is None:
        return 0, 0, 0, 0
    prompt_tokens = int(getattr(uso, "prompt_token_count", 0) or 0)
    candidates_tokens = int(getattr(uso, "candidates_token_count", 0) or 0)
    thoughts_tokens = int(getattr(uso, "thoughts_token_count", 0) or 0)
    cache_tokens = int(getattr(uso, "cached_content_token_count", 0) or 0)
    return prompt_tokens, candidates_tokens, thoughts_tokens, cache_tokens


def _construir_contents(
    contenido: str,
    adjuntos: Sequence[tuple[bytes, str]] | None = None,
) -> list[Any]:
    partes: list[Any] = [contenido]
    if adjuntos:
        for data, mime_type in adjuntos:
            partes.append(types.Part.from_bytes(data=data, mime_type=mime_type))
    return partes


def _validar_json_contra_esquema(texto: str, esquema: type[T]) -> T:
    limpio = texto.strip()
    if not limpio:
        raise ValueError("La respuesta de Gemini llegó vacía.")
    data = json.loads(limpio)
    return esquema.model_validate(data)


class ClienteGoogleGenAI:
    """Implementación de `ClienteIA` sobre el SDK oficial `google-genai`."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        genai_client: Any | None = None,
        max_reintentos: int = 2,
    ) -> None:
        self._settings = settings or cargar_configuracion()
        self._genai_client = genai_client
        self._max_reintentos = max(0, max_reintentos)

    def _obtener_sdk_client(self) -> Any:
        if self._genai_client is not None:
            return self._genai_client
        api_key = (
            self._settings.gemini_api_key.get_secret_value().strip()
            if self._settings.gemini_api_key is not None
            else ""
        )
        if not api_key:
            raise ConfiguracionIAModeloError("Falta configurar la variable GEMINI_API_KEY.")
        self._genai_client = genai.Client(api_key=api_key)
        return self._genai_client

    def _resolver_modelo(self, etapa: EtapaIA, override: str | None) -> str:
        if override is not None and override.strip():
            return override.strip()
        try:
            return self._settings.obtener_modelo_por_rol(etapa.value)
        except ValueError as exc:
            raise ConfiguracionIAModeloError(str(exc)) from exc

    def _resolver_nivel(self, etapa: EtapaIA, override: str | None) -> types.ThinkingLevel:
        if override is not None and override.strip():
            return _resolver_thinking_level(override)
        try:
            nivel_str = self._settings.obtener_thinking_por_rol(etapa.value)
        except ValueError as exc:
            raise ConfiguracionIAModeloError(str(exc)) from exc
        return _resolver_thinking_level(nivel_str)

    def invocar_estructurado(
        self,
        *,
        etapa: EtapaIA,
        esquema: type[T],
        system_instruction: str,
        contenido: str,
        documento_id: str | None = None,
        proyecto_ley_id: str | None = None,
        sb_client: Any | None = None,
        adjuntos: Sequence[tuple[bytes, str]] | None = None,
        prompt_version: str = "v1",
        modelo: str | None = None,
        thinking_level: str | None = None,
        ahora: datetime | None = None,
    ) -> InvocacionIAResultado[T]:
        """Invoca Gemini con salida estructurada, cortacircuitos mensual y persistencia."""
        verificar_cortacircuitos(sb_client, self._settings, ahora=ahora)

        modelo_efectivo = self._resolver_modelo(etapa, modelo)
        nivel_efectivo = self._resolver_nivel(etapa, thinking_level)
        sdk_client = self._obtener_sdk_client()

        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_schema=esquema,
            thinking_config=types.ThinkingConfig(thinking_level=nivel_efectivo),
        )
        contents = _construir_contents(contenido, adjuntos)

        tokens_entrada = 0
        tokens_salida = 0
        tokens_pensamiento = 0
        tokens_cache = 0
        intentos_realizados = 0
        ultimo_error: Exception | None = None
        resultado_validado: T | None = None

        for intento in range(self._max_reintentos + 1):
            intentos_realizados = intento + 1
            contents_intento = contents
            if intento > 0 and ultimo_error is not None:
                contents_intento = [
                    *contents,
                    (
                        "Tu respuesta anterior no cumplió el esquema JSON requerido "
                        f"({ultimo_error}). Devuelve únicamente JSON válido que cumpla el esquema."
                    ),
                ]
            respuesta = sdk_client.models.generate_content(
                model=modelo_efectivo,
                contents=contents_intento,
                config=config,
            )
            prompt_t, cand_t, thought_t, cache_t = _extraer_uso_tokens(respuesta)
            tokens_entrada += prompt_t
            # thoughts_token_count se suma a salida para un cálculo conservador de costo.
            tokens_salida += cand_t + thought_t
            tokens_pensamiento += thought_t
            tokens_cache += cache_t

            texto = getattr(respuesta, "text", None) or ""
            try:
                resultado_validado = _validar_json_contra_esquema(texto, esquema)
                break
            except (json.JSONDecodeError, ValidationError, ValueError) as exc:
                ultimo_error = exc

        if resultado_validado is None:
            raise ErrorValidacionIA(
                f"Salida inválida de {modelo_efectivo} para etapa '{etapa.value}' "
                f"tras {self._max_reintentos + 1} intentos: {ultimo_error}"
            ) from ultimo_error

        costo_usd = self._settings.calcular_costo_usd(
            modelo_efectivo, tokens_entrada, tokens_salida
        )

        analisis_ia_id: str | None = None
        version: int | None = None
        if sb_client is not None and (documento_id is not None or proyecto_ley_id is not None):
            analisis_ia_id, version = persistir_analisis_ia(
                sb_client,
                etapa=etapa,
                modelo=modelo_efectivo,
                prompt_version=prompt_version,
                resultado=resultado_validado,
                tokens_entrada=tokens_entrada,
                tokens_salida=tokens_salida,
                costo_usd=costo_usd,
                documento_id=documento_id,
                proyecto_ley_id=proyecto_ley_id,
            )

        return InvocacionIAResultado[T](
            resultado=resultado_validado,
            modelo=modelo_efectivo,
            etapa=etapa,
            prompt_version=prompt_version,
            tokens_entrada=tokens_entrada,
            tokens_salida=tokens_salida,
            tokens_pensamiento=tokens_pensamiento,
            tokens_cache=tokens_cache,
            costo_usd=costo_usd,
            analisis_ia_id=analisis_ia_id,
            version=version,
            intentos=intentos_realizados,
        )


def invocar_estructurado(
    *,
    etapa: EtapaIA,
    esquema: type[T],
    system_instruction: str,
    contenido: str,
    documento_id: str | None = None,
    proyecto_ley_id: str | None = None,
    sb_client: Any | None = None,
    genai_client: Any | None = None,
    settings: Settings | None = None,
    adjuntos: Sequence[tuple[bytes, str]] | None = None,
    prompt_version: str = "v1",
    modelo: str | None = None,
    thinking_level: str | None = None,
    max_reintentos: int = 2,
    ahora: datetime | None = None,
) -> T:
    """Función de conveniencia que delega en `ClienteGoogleGenAI` y devuelve el modelo `T`."""
    cliente = ClienteGoogleGenAI(
        settings=settings,
        genai_client=genai_client,
        max_reintentos=max_reintentos,
    )
    invocacion = cliente.invocar_estructurado(
        etapa=etapa,
        esquema=esquema,
        system_instruction=system_instruction,
        contenido=contenido,
        documento_id=documento_id,
        proyecto_ley_id=proyecto_ley_id,
        sb_client=sb_client,
        adjuntos=adjuntos,
        prompt_version=prompt_version,
        modelo=modelo,
        thinking_level=thinking_level,
        ahora=ahora,
    )
    return invocacion.resultado
