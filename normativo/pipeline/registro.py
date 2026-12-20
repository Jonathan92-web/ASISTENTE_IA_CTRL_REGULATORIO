"""Construcción y persistencia de registros pendientes y descartes del flujo normativo."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from normativo.db import calcular_alerta_desfase_fechas, limpiar_url
from normativo.ia.esquemas import (
    CategoriaExclusion,
    EstadoDocumento,
    PestanaFlujo,
    Relevancia,
    ResultadoAnalisis,
    Servicio,
    TipoDocumento,
)

_SERVICIOS_TRANSVERSALES: frozenset[str] = frozenset(
    {
        Servicio.hidrogeno.value,
        Servicio.todos.value,
    }
)
_SERVICIOS_ENERGIA: frozenset[str] = frozenset(
    {
        Servicio.energia_general.value,
        Servicio.energia_convencional.value,
        Servicio.energia_renovable.value,
        Servicio.energia_zni.value,
    }
)
_SERVICIOS_GAS_HIDROCARBUROS: frozenset[str] = frozenset(
    {
        Servicio.gas_general.value,
        Servicio.gas_natural.value,
        Servicio.gas_natural_licuado.value,
        Servicio.glp.value,
        Servicio.petroleo.value,
        Servicio.combustibles_liquidos.value,
        Servicio.biocombustibles.value,
    }
)


def _parsear_fecha(valor: date | datetime | str | None) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if not isinstance(valor, str) or not valor.strip():
        return None
    texto = valor.strip()
    try:
        return datetime.fromisoformat(texto.replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return date.fromisoformat(texto[:10])
        except ValueError:
            return None


def _fecha_a_iso(valor: date | None) -> str | None:
    return valor.isoformat() if valor is not None else None


def calcular_pestana_destino(
    *,
    tipo_documento: str | TipoDocumento,
    servicio: str | Servicio,
    acto_particular: bool = False,
) -> PestanaFlujo:
    """Determina la pestaña de destino siguiendo la prioridad de BR-007."""
    tipo_str = (
        tipo_documento.value if isinstance(tipo_documento, TipoDocumento) else str(tipo_documento)
    )
    servicio_str = servicio.value if isinstance(servicio, Servicio) else str(servicio)

    if tipo_str.strip().lower() == TipoDocumento.proyecto.value:
        return PestanaFlujo.proyectos
    if acto_particular:
        return PestanaFlujo.actos_particulares

    srv = servicio_str.strip().lower()
    if srv in _SERVICIOS_TRANSVERSALES:
        return PestanaFlujo.todos
    if srv in _SERVICIOS_ENERGIA:
        return PestanaFlujo.energia
    if srv in _SERVICIOS_GAS_HIDROCARBUROS:
        return PestanaFlujo.gas
    return PestanaFlujo.todos


def calcular_corte_mes(
    fecha_publicacion: date | str | None,
    fecha_emision: date | str | None,
    *,
    hoy: date | None = None,
) -> str:
    """Calcula el corte mensual `YYYY-MM` priorizando publicación y luego emisión."""
    fecha = (
        _parsear_fecha(fecha_publicacion)
        or _parsear_fecha(fecha_emision)
        or hoy
        or date.today()
    )
    return f"{fecha.year:04d}-{fecha.month:02d}"


def persistir_descarte(
    sb_client: Any,
    documento_id: str,
    *,
    categoria: CategoriaExclusion | str,
    motivo: str,
) -> None:
    """Marca un documento como descartado preservando categoría y motivo."""
    cat_str = categoria.value if isinstance(categoria, CategoriaExclusion) else str(categoria)
    motivo_limpio = motivo.strip() or "Excluido en etapa de triage."
    (
        sb_client.table("documentos")
        .update(
            {
                "estado": EstadoDocumento.descartado.value,
                "descarte_categoria": cat_str,
                "descarte_motivo": motivo_limpio,
            }
        )
        .eq("id", documento_id)
        .execute()
    )


def construir_payload_registro(
    documento: dict[str, Any],
    analisis: ResultadoAnalisis,
    *,
    hoy: date | None = None,
) -> dict[str, Any]:
    """Construye el payload de `registros` combinando metadatos del documento y salida IA."""
    tipo_doc = str(documento.get("tipo_documento") or TipoDocumento.definitivo.value)
    fecha_emision = _parsear_fecha(documento.get("fecha_emision"))
    fecha_publicacion = _parsear_fecha(documento.get("fecha_publicacion"))
    fecha_limite = _parsear_fecha(documento.get("comentarios_hasta"))
    if fecha_limite is None:
        for accion in analisis.acciones:
            if accion.tipo == "cierre_comentarios" and accion.fecha:
                fecha_accion = _parsear_fecha(accion.fecha)
                if fecha_accion is not None:
                    fecha_limite = fecha_accion
                    break

    estado_consulta: str | None = None
    if fecha_limite is not None:
        referencia_hoy = hoy or date.today()
        estado_consulta = "abierta" if fecha_limite >= referencia_hoy else "cerrada"

    acto_particular = bool(analisis.acto_particular)
    pestana = calcular_pestana_destino(
        tipo_documento=tipo_doc,
        servicio=analisis.servicio,
        acto_particular=acto_particular,
    )

    return {
        "documento_id": str(documento["id"]),
        "servicio": analisis.servicio.value,
        "actividad": analisis.actividad.value,
        "entidad_emisora": documento.get("entidad_emisora") or documento.get("entidad"),
        "tipo_norma": documento.get("tipo_norma"),
        "tipo_documento": tipo_doc,
        "numero": str(documento.get("numero") or "N/A"),
        "fecha_emision": _fecha_a_iso(fecha_emision),
        "fecha_publicacion": _fecha_a_iso(fecha_publicacion),
        "corte_mes": calcular_corte_mes(fecha_publicacion, fecha_emision, hoy=hoy),
        "titulo": analisis.titulo,
        "objeto": analisis.objeto,
        "proposito": analisis.proposito,
        "motivacion": analisis.motivacion,
        "normas_afectadas": [n.model_dump(mode="json") for n in analisis.normas_afectadas],
        "acto_particular": acto_particular,
        "highlights_raw": analisis.highlights_raw or analisis.highlights.a_texto_plano(),
        "highlights": analisis.highlights.model_dump(mode="json"),
        "efecto": analisis.efecto.value,
        "ubicacion_url": limpiar_url(documento.get("url_ubicacion")),
        "fecha_limite_comentarios": _fecha_a_iso(fecha_limite),
        "estado_consulta": estado_consulta,
        "acciones": [a.model_dump(mode="json") for a in analisis.acciones],
        "relevancia": analisis.relevancia.value,
        "pestana_destino": pestana.value,
        "alerta_desfase_fechas": calcular_alerta_desfase_fechas(fecha_emision, fecha_publicacion),
        "producto_final": bool(
            analisis.candidato_producto_final or analisis.relevancia == Relevancia.equipo_publico
        ),
        "titulo_boletin": analisis.titulo_boletin,
        "que_implica": analisis.que_implica,
    }


def crear_o_actualizar_registro_pendiente(
    sb_client: Any,
    documento: dict[str, Any],
    analisis: ResultadoAnalisis,
    *,
    hoy: date | None = None,
) -> dict[str, Any]:
    """Crea o actualiza la fila en `registros` y pasa el documento a `pendiente_revision`.

    Nunca sobrescribe un documento en estado `aprobado`. Aunque `relevancia == 'ninguna'`,
    el registro se crea para revisión humana explícita con aviso visible.
    """
    estado_actual = str(documento.get("estado") or "").strip().lower()
    if estado_actual == EstadoDocumento.aprobado.value:
        raise ValueError(
            f"No se puede sobrescribir el documento '{documento.get('id')}' "
            "porque ya está aprobado."
        )

    payload = construir_payload_registro(documento, analisis, hoy=hoy)
    respuesta = (
        sb_client.table("registros")
        .upsert(payload, on_conflict="documento_id")
        .execute()
    )
    (
        sb_client.table("documentos")
        .update({"estado": EstadoDocumento.pendiente_revision.value})
        .eq("id", documento["id"])
        .execute()
    )

    if respuesta.data and isinstance(respuesta.data[0], dict):
        return dict(respuesta.data[0])
    return payload
