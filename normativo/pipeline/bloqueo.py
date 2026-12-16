"""Bloqueo lógico de corridas de scraping en `runs` con latido y expiración."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

TIMEOUT_LATIDO_MINUTOS = 15
_DISPARADORES_BLOQUEANTES = {"cron_programado", "manual_boton"}


class CorridaBloqueadaError(RuntimeError):
    """Se lanza cuando ya existe una corrida de scraping activa en `runs`."""


def _ahora_utc(ahora: datetime | None) -> datetime:
    if ahora is None:
        return datetime.now(UTC)
    if ahora.tzinfo is None:
        return ahora.replace(tzinfo=UTC)
    return ahora.astimezone(UTC)


def _parsear_iso(valor: Any) -> datetime | None:
    if isinstance(valor, datetime):
        return _ahora_utc(valor)
    if not isinstance(valor, str) or not valor.strip():
        return None
    try:
        dt = datetime.fromisoformat(valor.replace("Z", "+00:00"))
        return _ahora_utc(dt)
    except ValueError:
        return None


def expirar_corridas_abandonadas(
    client: Any,
    *,
    ahora: datetime | None = None,
    timeout_minutos: int = TIMEOUT_LATIDO_MINUTOS,
) -> int:
    """Marca como `fallida` toda corrida `en_curso` cuyo latido expiró."""
    ahora_dt = _ahora_utc(ahora)
    limite = ahora_dt - timedelta(minutes=timeout_minutos)

    consulta = client.table("runs").select("*").eq("estado", "en_curso").execute()
    expiradas = 0
    for fila in consulta.data:
        latido_raw = fila.get("heartbeat_at") or fila.get("ultimo_latido")
        latido_dt = _parsear_iso(latido_raw)
        if latido_dt is None or latido_dt >= limite:
            continue

        client.table("runs").update(
            {
                "estado": "fallida",
                "fin": ahora_dt.isoformat(),
            }
        ).eq("id", fila["id"]).execute()
        expiradas += 1

    return expiradas


def adquirir_bloqueo_corrida(
    client: Any,
    *,
    disparador: str,
    fuente_id: str | None = None,
    workflow_run_id: str | None = None,
    fuentes_total: int = 0,
    ahora: datetime | None = None,
) -> str:
    """Adquiere un registro `en_curso` en `runs`, respetando el bloqueo de scraping."""
    ahora_dt = _ahora_utc(ahora)
    expirar_corridas_abandonadas(client, ahora=ahora_dt)

    if disparador in _DISPARADORES_BLOQUEANTES:
        activas = client.table("runs").select("*").eq("estado", "en_curso").execute()
        for fila in activas.data:
            if fila.get("disparador") in _DISPARADORES_BLOQUEANTES:
                raise CorridaBloqueadaError(
                    f"Ya existe una corrida de scraping en curso (id={fila.get('id')})."
                )

    ahora_iso = ahora_dt.isoformat()
    payload: dict[str, Any] = {
        "disparador": disparador,
        "fuente_id": fuente_id,
        "workflow_run_id": workflow_run_id,
        "inicio": ahora_iso,
        "estado": "en_curso",
        "heartbeat_at": ahora_iso,
        "fuentes_total": fuentes_total,
        "fuentes_procesadas": 0,
        "nuevos": 0,
        "modificados": 0,
        "descartados": 0,
        "errores": 0,
    }

    try:
        creado = client.table("runs").insert(payload).execute()
    except Exception as exc:
        mensaje = str(exc).lower()
        if (
            "23505" in mensaje
            or "unique" in mensaje
            or "runs_una_sola_corrida_scraping_idx" in mensaje
        ):
            raise CorridaBloqueadaError(
                "Ya existe una corrida de scraping en curso."
            ) from exc
        raise

    return str(creado.data[0]["id"])


def actualizar_latido(
    client: Any,
    run_id: str,
    *,
    fuentes_procesadas: int | None = None,
    detalle: dict[str, Any] | None = None,
    ahora: datetime | None = None,
) -> None:
    """Actualiza `heartbeat_at` y progreso opcional de la corrida en curso."""
    ahora_dt = _ahora_utc(ahora)
    payload: dict[str, Any] = {"heartbeat_at": ahora_dt.isoformat()}
    if fuentes_procesadas is not None:
        payload["fuentes_procesadas"] = fuentes_procesadas
    if detalle is not None:
        payload["detalle"] = detalle

    client.table("runs").update(payload).eq("id", run_id).execute()


def finalizar_corrida(
    client: Any,
    run_id: str,
    *,
    estado: str,
    nuevos: int = 0,
    modificados: int = 0,
    descartados: int = 0,
    errores: int = 0,
    fuentes_procesadas: int = 0,
    detalle: dict[str, Any] | None = None,
    ahora: datetime | None = None,
) -> None:
    """Cierra la corrida en `runs` con métricas finales y hora de finalización."""
    ahora_dt = _ahora_utc(ahora)
    payload: dict[str, Any] = {
        "estado": estado,
        "fin": ahora_dt.isoformat(),
        "nuevos": nuevos,
        "modificados": modificados,
        "descartados": descartados,
        "errores": errores,
        "fuentes_procesadas": fuentes_procesadas,
    }
    if detalle is not None:
        payload["detalle"] = detalle

    client.table("runs").update(payload).eq("id", run_id).execute()
