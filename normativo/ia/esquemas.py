"""Esquemas Pydantic v2 y enums sincronizados con `supabase/migrations/001_modelo.sql`."""

from enum import StrEnum
from typing import Literal, Self

from pydantic import BaseModel, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Enums sincronizados 1 a 1 con supabase/migrations/001_modelo.sql
# ---------------------------------------------------------------------------


class Servicio(StrEnum):
    gas_general = "gas_general"
    gas_natural = "gas_natural"
    gas_natural_licuado = "gas_natural_licuado"
    glp = "glp"
    energia_general = "energia_general"
    energia_convencional = "energia_convencional"
    energia_renovable = "energia_renovable"
    energia_zni = "energia_zni"
    petroleo = "petroleo"
    combustibles_liquidos = "combustibles_liquidos"
    biocombustibles = "biocombustibles"
    hidrogeno = "hidrogeno"
    todos = "todos"


class Actividad(StrEnum):
    produccion = "produccion"
    generacion = "generacion"
    transporte = "transporte"
    transmision = "transmision"
    distribucion = "distribucion"
    comercializacion = "comercializacion"
    varios = "varios"
    otro = "otro"
    acondicionamiento = "acondicionamiento"
    almacenamiento = "almacenamiento"
    restitucion = "restitucion"


class EntidadEmisora(StrEnum):
    cr = "cr"
    conpes = "conpes"
    sspd = "sspd"
    mme = "mme"
    upme = "upme"
    creg = "creg"
    mhacienda = "mhacienda"
    mads = "mads"
    anh = "anh"
    gestor_mercado = "gestor_mercado"
    otro = "otro"


class TipoNorma(StrEnum):
    ley = "ley"
    decreto = "decreto"
    resolucion = "resolucion"
    circular = "circular"
    d_conpes = "d_conpes"
    acuerdo = "acuerdo"
    informe = "informe"
    boletin = "boletin"
    auto = "auto"
    otro = "otro"


class TipoDocumento(StrEnum):
    proyecto = "proyecto"
    definitivo = "definitivo"


class Efecto(StrEnum):
    modifica = "modifica"
    adiciona = "adiciona"
    deroga = "deroga"
    ninguno = "ninguno"


class TipoRelacion(StrEnum):
    modifica = "modifica"
    adiciona = "adiciona"
    deroga = "deroga"
    subroga = "subroga"
    sustituye = "sustituye"
    referencia = "referencia"
    relacionado = "relacionado"


class Relevancia(StrEnum):
    equipo = "equipo"
    equipo_publico = "equipo_publico"
    ninguna = "ninguna"


class PestanaFlujo(StrEnum):
    todos = "todos"
    energia = "energia"
    gas = "gas"
    proyectos = "proyectos"
    actos_particulares = "actos_particulares"


class EtapaIA(StrEnum):
    triage = "triage"
    analisis = "analisis"
    redaccion = "redaccion"


class TriageDecision(StrEnum):
    excluir = "excluir"
    relevante = "relevante"
    dudoso = "dudoso"


class CategoriaExclusion(StrEnum):
    giro_pago = "giro_pago"
    administrativo_entidad = "administrativo_entidad"
    informativo = "informativo"
    fuera_de_alcance = "fuera_de_alcance"
    otro = "otro"


class EstadoDocumento(StrEnum):
    nuevo = "nuevo"
    descartado = "descartado"
    pendiente_revision = "pendiente_revision"
    aprobado = "aprobado"
    rechazado = "rechazado"
    error = "error"


# ---------------------------------------------------------------------------
# Modelos de salida estructurada para etapas de IA
# ---------------------------------------------------------------------------


def _validar_no_vacio(valor: str, nombre_campo: str) -> str:
    limpio = valor.strip()
    if not limpio:
        raise ValueError(f"El campo '{nombre_campo}' no puede estar vacío.")
    return limpio


class ResultadoTriage(BaseModel):
    """Salida estructurada de la etapa de triage conservador."""

    decision: TriageDecision
    categoria: CategoriaExclusion | None = None
    motivo: str
    confianza: float = Field(ge=0.0, le=1.0)
    acto_particular: bool = False

    @field_validator("motivo")
    @classmethod
    def _motivo_no_vacio(cls, v: str) -> str:
        return _validar_no_vacio(v, "motivo")

    @model_validator(mode="after")
    def _validar_reglas_triage(self) -> Self:
        if self.acto_particular and self.decision == TriageDecision.excluir:
            raise ValueError(
                "Un acto particular no puede excluirse en triage; "
                "debe ir a la pestaña correspondiente."
            )
        if self.decision == TriageDecision.excluir and self.categoria is None:
            raise ValueError("La categoría de exclusión es obligatoria cuando decision='excluir'.")
        return self


class IdeaHighlight(BaseModel):
    """Una idea individual dentro de los highlights estructurados."""

    etiqueta: str | None = None
    texto: str
    sub: list[str] = Field(default_factory=list)

    @field_validator("etiqueta")
    @classmethod
    def _limpiar_etiqueta(cls, v: str | None) -> str | None:
        if v is None:
            return None
        limpia = v.strip().rstrip(":").strip()
        return limpia or None

    @field_validator("texto")
    @classmethod
    def _texto_no_vacio(cls, v: str) -> str:
        return _validar_no_vacio(v, "texto")


class HighlightsEstructurados(BaseModel):
    """Resumen ejecutivo estructurado (párrafo de contexto y/o lista de ideas)."""

    contexto: str | None = None
    ideas: list[IdeaHighlight] = Field(default_factory=list)

    @model_validator(mode="after")
    def _exigir_contenido(self) -> Self:
        tiene_contexto = self.contexto is not None and self.contexto.strip() != ""
        if not self.ideas and not tiene_contexto:
            raise ValueError(
                "HighlightsEstructurados requiere al menos una idea o un párrafo de contexto."
            )
        return self

    def a_texto_plano(self) -> str:
        """Renderiza los highlights a texto plano legible."""
        partes: list[str] = []
        if self.contexto and self.contexto.strip():
            partes.append(self.contexto.strip())
        for idea in self.ideas:
            prefijo = (
                f"{idea.etiqueta.strip()}: " if idea.etiqueta and idea.etiqueta.strip() else ""
            )
            partes.append(f"- {prefijo}{idea.texto.strip()}")
            for sub_item in idea.sub:
                if sub_item.strip():
                    partes.append(f"  - {sub_item.strip()}")
        return "\n".join(partes)


class NormaAfectada(BaseModel):
    """Referencia compacta a una norma afectada por el documento."""

    tipo: str
    numero: str
    anio: int | None = None


class AccionNormativa(BaseModel):
    """Acción o hito temporal derivado del documento."""

    tipo: Literal["cierre_comentarios", "plazo_cumplimiento", "socializacion", "otro"]
    fecha: str | None = None
    descripcion: str


class RelacionExtraida(BaseModel):
    """Relación normativa respaldada obligatoriamente por evidencia literal (BR-012)."""

    tipo_relacion: TipoRelacion
    destino_texto: str
    destino_clave: str | None = None
    detalle: str | None = None
    campo_fuente: str = "Texto_Completo"
    evidencia: str

    @field_validator("destino_texto")
    @classmethod
    def _destino_texto_no_vacio(cls, v: str) -> str:
        return _validar_no_vacio(v, "destino_texto")

    @field_validator("campo_fuente")
    @classmethod
    def _normalizar_campo_fuente(cls, v: str) -> str:
        normalizado = v.strip().lower().replace("í", "i").replace("é", "e")
        if normalizado in {"objeto", "epigrafe", "titulo", "titulo_oficial"}:
            return "Objeto"
        if normalizado in {"highlights", "highlight", "resumen"}:
            return "Highlights"
        if normalizado in {"croma_amendments", "croma", "amendments"}:
            return "Croma_Amendments"
        if normalizado == "manual":
            return "Manual"
        return "Texto_Completo"

    @field_validator("evidencia")
    @classmethod
    def _evidencia_no_vacia(cls, v: str) -> str:
        return _validar_no_vacio(v, "evidencia")


class ResultadoAnalisis(BaseModel):
    """Salida estructurada de la etapa de análisis normativo."""

    proposito: str
    motivacion: str
    servicio: Servicio
    actividad: Actividad
    efecto: Efecto
    normas_afectadas: list[NormaAfectada] = Field(default_factory=list)
    relaciones: list[RelacionExtraida] = Field(default_factory=list)
    acciones: list[AccionNormativa] = Field(default_factory=list)
    relevancia: Relevancia
    pestana_destino: PestanaFlujo
    acto_particular: bool = False
    titulo: str
    objeto: str
    titulo_boletin: str
    highlights: HighlightsEstructurados
    highlights_raw: str | None = None
    que_implica: str | None = None
    candidato_producto_final: bool = False

    @model_validator(mode="after")
    def _sincronizar_derivados(self) -> Self:
        if self.highlights_raw is None or not self.highlights_raw.strip():
            self.highlights_raw = self.highlights.a_texto_plano()
        if self.relevancia == Relevancia.equipo_publico:
            self.candidato_producto_final = True
        return self


class ResultadoRedaccion(BaseModel):
    """Salida estructurada de la etapa de redacción editorial."""

    titulo_sugerido: str
    parrafos: list[str] = Field(min_length=1)
    que_implica: str | None = None

    @field_validator("titulo_sugerido")
    @classmethod
    def _titulo_no_vacio(cls, v: str) -> str:
        return _validar_no_vacio(v, "titulo_sugerido")

    @field_validator("parrafos")
    @classmethod
    def _parrafos_no_vacios(cls, v: list[str]) -> list[str]:
        limpios = [p.strip() for p in v if isinstance(p, str) and p.strip()]
        if not limpios:
            raise ValueError("El campo 'parrafos' debe contener al menos un párrafo no vacío.")
        return limpios

    @field_validator("que_implica")
    @classmethod
    def _normalizar_que_implica(cls, v: str | None) -> str | None:
        if v is None:
            return None
        limpio = v.strip()
        return limpio or None

    @property
    def texto_redaccion(self) -> str:
        """Concatena los párrafos redactados separados por doble salto de línea."""
        return "\n\n".join(self.parrafos)
