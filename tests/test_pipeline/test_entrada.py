"""Pruebas unitarias para `preparar_entrada` y carga de cuerpo completo (Bug #1)."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from normativo.pipeline.entrada import (
    construir_texto_para_ia,
    extraer_pdfs_para_ia,
    preparar_entrada,
)
from normativo.sources.croma_client import CromaCuotaAgotadaError

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


class _CromaDetalleFake:
    def __init__(self, *, lanzar_402: bool = False) -> None:
        self.lanzar_402 = lanzar_402
        self.llamadas: list[str] = []

    def obtener_acto_creg(self, act_id: str) -> Any:
        self.llamadas.append(act_id)
        if self.lanzar_402:
            raise CromaCuotaAgotadaError("Cuota agotada (402)")
        raw = json.loads((FIXTURES / "croma_creg_act_detalle.json").read_text(encoding="utf-8"))
        return SimpleNamespace(data=raw["data"])


def test_preparar_entrada_creg_carga_texto_completo_y_documento_tecnico() -> None:
    croma = _CromaDetalleFake()
    descargas: list[str] = []

    def _descargar(url: str) -> bytes:
        descargas.append(url)
        return b"%PDF-1.4\n1 0 obj\n<< /Type /Pages /Count 2 >>\nendobj\n%%EOF"

    documento: dict[str, Any] = {
        "id": "doc-creg-101-147",
        "numero": "101 147",
        "epigrafe": "Por la cual se modifica la metodología de remuneración",
        "pistas": {"croma_act_id": "creg:resolution:101_147_2026"},
        "anexos": [],
    }

    insumo = preparar_entrada(documento, croma=croma, descargador=_descargar)

    assert croma.llamadas == ["creg:resolution:101_147_2026"]
    assert insumo.solo_epigrafe is False
    assert insumo.texto_principal is not None
    assert len(insumo.texto_principal) > len(documento["epigrafe"])
    assert "RESUELVE:" in insumo.texto_principal
    assert insumo.titulo_completo is not None
    assert "distribución de energía eléctrica en el SIN" in insumo.titulo_completo
    assert len(insumo.amendments_croma) == 1
    assert any("documento_creg_901_474_2026.pdf" in url.lower() for url in descargas)
    pdfs = extraer_pdfs_para_ia(insumo)
    assert len(pdfs) == 1
    assert "RESUELVE:" in construir_texto_para_ia(insumo)


def test_preparar_entrada_sin_cuerpo_advierte_en_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    croma = _CromaDetalleFake(lanzar_402=True)
    documento: dict[str, Any] = {
        "id": "doc-sin-cuerpo",
        "numero": "101 199",
        "epigrafe": "Por la cual se adopta una medida transitoria",
        "pistas": {"croma_act_id": "creg:resolution:101_199_2026"},
        "anexos": [],
    }

    with caplog.at_level(logging.WARNING):
        insumo = preparar_entrada(documento, croma=croma)

    assert insumo.solo_epigrafe is True
    assert insumo.texto_principal == documento["epigrafe"]
    assert any("solo el epígrafe" in rec.message.lower() for rec in caplog.records)


def test_preparar_entrada_no_croma_descarga_pdf_en_memoria() -> None:
    documento: dict[str, Any] = {
        "id": "doc-mme-1",
        "numero": "40585",
        "epigrafe": "Por la cual se define un lineamiento",
        "url_ubicacion": "https://www.minenergia.gov.co/resolucion_40585.pdf",
        "pistas": {},
        "anexos": [],
    }

    def _descargar(_url: str) -> bytes:
        return b"%PDF-1.4\n1 0 obj\n<< /Type /Pages /Count 3 >>\nendobj\n%%EOF"

    insumo = preparar_entrada(documento, descargador=_descargar)

    assert insumo.solo_epigrafe is False
    assert insumo.paginas_pdf_estimadas == 3
    assert len(extraer_pdfs_para_ia(insumo)) == 1


def test_deduplica_anexos_por_stem_prioriza_docx_y_omite_acto_principal() -> None:
    import io

    from docx import Document

    buf = io.BytesIO()
    doc_word = Document()
    doc_word.add_paragraph("Contenido de la memoria justificativa en DOCX.")
    doc_word.save(buf)
    docx_bytes = buf.getvalue()

    descargas: list[str] = []

    def _descargar(url: str) -> bytes:
        descargas.append(url)
        return docx_bytes if url.endswith(".docx") else b"%PDF-1.4\n%%EOF"

    documento: dict[str, Any] = {
        "id": "doc-creg-101-141",
        "numero": "101 141",
        "epigrafe": "Por la cual se dictan medidas transitorias",
        "texto_limpio": "Texto completo del acto principal ya cargado desde Croma.",
        "pistas": {"croma_act_id": "creg:resolution:101_141_2026"},
        "anexos": [
            {
                "tipo": "anexo",
                "nombre": "Resolución_CREG_101_141_2026.docx",
                "url": "https://example.com/Res_101_141.docx",
                "formato": "docx",
            },
            {
                "tipo": "anexo",
                "nombre": "Resolución_CREG_101_141_2026.pdf",
                "url": "https://example.com/Res_101_141.pdf",
                "formato": "pdf",
            },
            {
                "tipo": "memoria_justificativa",
                "nombre": "Documento_CREG_901_465_2026.pdf",
                "url": "https://example.com/Documento_CREG_901_465_2026.pdf",
                "formato": "pdf",
            },
            {
                "tipo": "memoria_justificativa",
                "nombre": "Documento_CREG_901_465_2026.docx",
                "url": "https://example.com/Documento_CREG_901_465_2026.docx",
                "formato": "docx",
            },
        ],
    }

    insumo = preparar_entrada(documento, descargador=_descargar)
    assert descargas == ["https://example.com/Documento_CREG_901_465_2026.docx"]
    assert insumo.texto_principal == documento["texto_limpio"]
    assert "memoria justificativa en DOCX" in construir_texto_para_ia(insumo)


def test_deduplica_anexos_usa_pdf_si_no_hay_docx() -> None:
    descargas: list[str] = []

    def _descargar(url: str) -> bytes:
        descargas.append(url)
        return b"%PDF-1.4\n1 0 obj\n<< /Type /Pages /Count 2 >>\nendobj\n%%EOF"

    documento: dict[str, Any] = {
        "id": "doc-creg-solo-pdf",
        "numero": "101 150",
        "texto_limpio": "Texto completo del acto principal.",
        "pistas": {},
        "anexos": [
            {
                "tipo": "memoria_justificativa",
                "nombre": "Documento_CREG_901_490_2026.pdf",
                "url": "https://example.com/Documento_CREG_901_490_2026.pdf",
                "formato": "pdf",
            }
        ],
    }

    insumo = preparar_entrada(documento, descargador=_descargar)
    assert descargas == ["https://example.com/Documento_CREG_901_490_2026.pdf"]
    assert len(extraer_pdfs_para_ia(insumo)) == 1


def test_construir_texto_triage_acota_y_excluye_memorias() -> None:
    from normativo.pipeline.entrada import InsumoDocumento, construir_texto_triage

    texto_largo = "A" * 5500
    insumo = InsumoDocumento(
        texto_principal=texto_largo,
        anexos_binarios=[
            {
                "tipo": "memoria_justificativa",
                "nombre": "Documento_CREG_901_465_2026.docx",
                "texto": "MEMORIA_EXTENSA_QUE_NO_DEBE_IR_A_TRIAGE",
            }
        ],
        contenido_hash="hash-demo",
    )

    extracto = construir_texto_triage(insumo)
    assert len(extracto) == 4000
    assert "MEMORIA_EXTENSA_QUE_NO_DEBE_IR_A_TRIAGE" not in extracto
