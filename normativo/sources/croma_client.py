"""Cliente HTTP síncrono para Croma API (`api.croma.run`)."""

from __future__ import annotations

from typing import Any

import httpx
from pydantic import BaseModel, Field

UMBRAL_ALERTA_CUOTA = 200


class CromaError(RuntimeError):
    """Error base al consultar Croma API."""


class CromaCuotaAgotadaError(CromaError):
    """Error lanzado cuando Croma API responde HTTP 402 (cuota agotada)."""


class TelemetriaCroma(BaseModel):
    """Cabeceras de cuota y caché devueltas por Croma API."""

    rate_limit_limit: int | None = None
    rate_limit_remaining: int | None = None
    rate_limit_reset: str | None = None
    cache: str | None = None
    alerta_cuota_baja: bool = False


class RespuestaCroma(BaseModel):
    """Respuesta normalizada de un endpoint de Croma API."""

    data: dict[str, Any] = Field(default_factory=dict)
    telemetria: TelemetriaCroma = Field(default_factory=TelemetriaCroma)
    rate_limit_limit: int | None = None
    rate_limit_remaining: int | None = None
    rate_limit_reset: str | None = None
    cache: str | None = None
    alerta_cuota_baja: bool = False


CromaRespuesta = RespuestaCroma


def _parsear_entero(valor: str | None) -> int | None:
    if valor is None:
        return None
    try:
        return int(valor)
    except ValueError:
        return None


def _extraer_telemetria(headers: httpx.Headers) -> TelemetriaCroma:
    limit = _parsear_entero(headers.get("X-RateLimit-Limit"))
    remaining = _parsear_entero(headers.get("X-RateLimit-Remaining"))
    reset = headers.get("X-RateLimit-Reset")
    cache = headers.get("X-Cache")
    alerta = remaining is not None and remaining < UMBRAL_ALERTA_CUOTA
    return TelemetriaCroma(
        rate_limit_limit=limit,
        rate_limit_remaining=remaining,
        rate_limit_reset=reset,
        cache=cache,
        alerta_cuota_baja=alerta,
    )


class CromaClient:
    """Cliente REST síncrono para endpoints de Dataset de Croma API."""

    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = "https://api.croma.run",
        timeout: float = 30.0,
        http_client: httpx.Client | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.ultima_telemetria: TelemetriaCroma | None = None
        self._owns_client = http_client is None
        if http_client is not None:
            self._client = http_client
        else:
            kwargs: dict[str, Any] = {
                "base_url": self.base_url,
                "timeout": self.timeout,
                "headers": {
                    "Authorization": f"Bearer {api_key}",
                    "Accept": "application/json",
                },
            }
            if transport is not None:
                kwargs["transport"] = transport
            self._client = httpx.Client(**kwargs)

    def __enter__(self) -> CromaClient:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def close(self) -> None:
        """Cierra el cliente HTTP subyacente si fue creado por esta instancia."""
        if self._owns_client:
            self._client.close()

    def post(self, path: str, payload: dict[str, Any] | None = None) -> RespuestaCroma:
        """Ejecuta una petición POST a Croma API y desenvuelve `data`."""
        ruta = path if path.startswith("/") else f"/{path}"
        url = f"{self.base_url}{ruta}"
        resp = self._client.post(
            url,
            json=payload or {},
            headers={"Authorization": f"Bearer {self._api_key}"},
        )
        telemetria = _extraer_telemetria(resp.headers)
        self.ultima_telemetria = telemetria

        if resp.status_code == 402:
            mensaje = "Cuota mensual de Croma API agotada (HTTP 402)"
            try:
                err_json = resp.json()
                err_msg = err_json.get("error", {}).get("message")
                if isinstance(err_msg, str) and err_msg.strip():
                    mensaje = err_msg
            except Exception:  # noqa: BLE001
                pass
            raise CromaCuotaAgotadaError(mensaje)

        if resp.status_code >= 400:
            raise CromaError(f"Error Croma API HTTP {resp.status_code}: {resp.text}")

        cuerpo = resp.json()
        data = cuerpo["data"] if isinstance(cuerpo, dict) and "data" in cuerpo else cuerpo
        if not isinstance(data, dict):
            data = {"result": data}

        return RespuestaCroma(
            data=data,
            telemetria=telemetria,
            rate_limit_limit=telemetria.rate_limit_limit,
            rate_limit_remaining=telemetria.rate_limit_remaining,
            rate_limit_reset=telemetria.rate_limit_reset,
            cache=telemetria.cache,
            alerta_cuota_baja=telemetria.alerta_cuota_baja,
        )

    def buscar_actos_creg(
        self,
        *,
        kind: str | None = None,
        year: int | None = None,
        issued_from: str | None = None,
        issued_to: str | None = None,
        query: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
        limit: int | None = None,
        offset: int | None = None,
        **extra: Any,
    ) -> RespuestaCroma:
        """Consulta `/co/creg/acts-search/v1`."""
        payload: dict[str, Any] = {
            "kind": kind,
            "year": year,
            "issued_from": issued_from,
            "issued_to": issued_to,
            "query": query,
            "page": page,
            "per_page": per_page,
            "limit": limit,
            "offset": offset,
            **extra,
        }
        limpio = {k: v for k, v in payload.items() if v is not None}
        return self.post("/co/creg/acts-search/v1", limpio)

    def obtener_acto_creg(
        self,
        act_id: str,
        *,
        offset: int = 0,
        limit: int = 200000,
    ) -> RespuestaCroma:
        """Consulta `/co/creg/act/v1` para obtener texto, anexos y enmiendas."""
        act_id_limpio = act_id.strip() if isinstance(act_id, str) else ""
        if not act_id_limpio:
            raise ValueError("act_id es obligatorio y no puede estar vacío")

        payload: dict[str, Any] = {"act_id": act_id_limpio}
        if offset != 0 or limit != 200000:
            payload["offset"] = offset
            payload["limit"] = limit

        return self.post("/co/creg/act/v1", payload)

    def buscar_gaceta_congreso(
        self,
        *,
        query: str | None = None,
        published_from: str | None = None,
        published_to: str | None = None,
        chamber: str | None = None,
        kind: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
        limit: int | None = None,
        offset: int | None = None,
        **extra: Any,
    ) -> RespuestaCroma:
        """Consulta `/co/imprenta/gaceta-documents-search/v1`."""
        payload: dict[str, Any] = {
            "query": query,
            "published_from": published_from,
            "published_to": published_to,
            "chamber": chamber,
            "kind": kind,
            "page": page,
            "per_page": per_page,
            "limit": limit,
            "offset": offset,
            **extra,
        }
        limpio = {k: v for k, v in payload.items() if v is not None}
        return self.post("/co/imprenta/gaceta-documents-search/v1", limpio)
