"""Esquemas de CUU-022 Consultar estado de comprobante (ventas y compras en una sola consulta)."""

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel

from app.schemas_comprobantes import AsientoComprobanteOut
from app.schemas_validaciones import DiferenciaOut, ValidacionArcaOut


class ContraparteEstadoOut(BaseModel):
    id: int
    cuit: str | None
    razon_social: str | None


class ComprobanteEstadoOut(BaseModel):
    """Una fila del listado (paso 2): el comprobante con sus estados contable y fiscal."""

    tabla: str  # COMPRA / VENTA
    id: int
    tipo_comprobante: str | None
    numero: str
    fecha_emision: date | None
    contraparte: ContraparteEstadoOut | None
    moneda: str | None
    importe_total: Decimal | None
    estado: str | None  # estado contable: PENDIENTE / CONTABILIZADA / ANULADA
    estado_fiscal: str  # validación con ARCA (CUU-017)
    tiene_cae: bool


class DocumentoOrigenOut(BaseModel):
    """Comprobante digital del que surgió el registro (CUU-016), si se cargó por OCR/NLP."""

    id_documento: int
    nombre_archivo: str | None
    fecha_carga: datetime | None
    fecha_registro: datetime | None
    usuario: str | None
    motor_ocr: str | None
    campos_corregidos: int


class EstadoComprobanteOut(ComprobanteEstadoOut):
    """Pasos 4-6: estado actual, observaciones e historial de validaciones."""

    cae: str | None
    cae_vencimiento: date | None
    asiento: AsientoComprobanteOut | None
    documento: DocumentoOrigenOut | None
    # 5.b: inconsistencias de la última validación respondida (vacío si no tiene observaciones).
    observaciones: list[DiferenciaOut]
    mensaje_fiscal: str | None
    # 6: del intento más reciente al más antiguo; vacío si nunca se validó (6.a).
    validaciones: list[ValidacionArcaOut]
