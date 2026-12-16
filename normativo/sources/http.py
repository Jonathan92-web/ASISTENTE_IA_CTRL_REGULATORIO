"""Cliente HTTP respetuoso basado en Scrapling `Fetcher` simple."""

from __future__ import annotations

import time
from typing import Any

from scrapling.fetchers import Fetcher

USER_AGENT = "ControlNormativoViable/0.1 (+https://viableconsultores.com)"


class ClienteHttpScrapling:
    """Envoltorio sobre `scrapling.fetchers.Fetcher` con rate-limit y reintentos."""

    def __init__(
        self,
        *,
        user_agent: str = USER_AGENT,
        timeout: float = 30.0,
        min_intervalo_seg: float = 1.0,
        max_reintentos: int = 3,
        backoff_base_seg: float = 1.0,
    ) -> None:
        self.user_agent = user_agent
        self.timeout = timeout
        self.min_intervalo_seg = min_intervalo_seg
        self.max_reintentos = max(1, max_reintentos)
        self.backoff_base_seg = backoff_base_seg
        self._ultimo_request_ts: float | None = None

    def _esperar_rate_limit(self) -> None:
        if self._ultimo_request_ts is None or self.min_intervalo_seg <= 0:
            return
        transcurrido = time.monotonic() - self._ultimo_request_ts
        faltante = self.min_intervalo_seg - transcurrido
        if faltante > 0:
            time.sleep(faltante)

    def obtener_pagina(self, url: str) -> Any:
        """Obtiene una página web usando `Fetcher` simple sin evasión."""
        ultimo_error: Exception | None = None
        for intento in range(self.max_reintentos):
            self._esperar_rate_limit()
            self._ultimo_request_ts = time.monotonic()
            try:
                return Fetcher.get(
                    url,
                    headers={"User-Agent": self.user_agent},
                    timeout=self.timeout,
                    stealthy_headers=False,
                    impersonate=None,
                )
            except Exception as exc:  # noqa: BLE001
                ultimo_error = exc
                if intento + 1 < self.max_reintentos and self.backoff_base_seg > 0:
                    time.sleep(self.backoff_base_seg * (2**intento))

        assert ultimo_error is not None
        raise ultimo_error

    def descargar_bytes(self, url: str) -> bytes:
        """Descarga el contenido binario de una URL usando `obtener_pagina`."""
        respuesta = self.obtener_pagina(url)
        body = getattr(respuesta, "body", None)
        if isinstance(body, bytes):
            return body
        if isinstance(body, str):
            return body.encode("utf-8")
        html = getattr(respuesta, "html_content", None)
        if isinstance(html, str):
            return html.encode("utf-8")
        texto = getattr(respuesta, "text", None)
        if isinstance(texto, str):
            return texto.encode("utf-8")
        return bytes(respuesta)
