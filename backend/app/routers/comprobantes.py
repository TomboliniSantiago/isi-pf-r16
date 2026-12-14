"""CUU-022 Consultar estado de comprobante: ventas y compras con sus estados contable y fiscal."""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import usuario_habilitado
from app.models import EstadoCompra, EstadoFiscal, Usuario
from app.schemas_comprobantes import AsientoComprobanteOut
from app.schemas_estado_comprobantes import (
    ComprobanteEstadoOut,
    ContraparteEstadoOut,
    DocumentoOrigenOut,
    EstadoComprobanteOut,
)
from app.schemas_validaciones import DiferenciaOut, validacion_out
from app.services import estado_comprobantes_service as servicio
from app.services.estado_comprobantes_service import Fila
from app.services.validaciones_service import VENTA

router = APIRouter(prefix="/api/comprobantes", tags=["Estado de comprobantes"])

Tabla = Literal["COMPRA", "VENTA"]


def _fila_out(fila: Fila) -> dict:
    c = fila.comprobante
    contraparte = fila.contraparte
    return {
        "tabla": fila.tabla,
        "id": c.id_venta if fila.tabla == VENTA else c.id_compra,
        "tipo_comprobante": c.tipo_comprobante,
        "numero": c.numero,
        "fecha_emision": c.fecha_emision,
        "contraparte": ContraparteEstadoOut(
            id=contraparte.id_cliente if fila.tabla == VENTA else contraparte.id_proveedor,
            cuit=contraparte.cuit,
            razon_social=contraparte.razon_social,
        )
        if contraparte
        else None,
        "moneda": c.moneda,
        "importe_total": c.importe_total,
        "estado": c.estado,
        "estado_fiscal": c.estado_fiscal or EstadoFiscal.PENDIENTE,
        "tiene_cae": bool(c.cae),
    }


# Consulta: cualquier usuario con sesión (incluido el rol Consulta).
@router.get("", response_model=list[ComprobanteEstadoOut])
def listar(
    tabla: Tabla | None = None,
    desde: date | None = None,
    hasta: date | None = None,
    estado: EstadoCompra | None = None,
    estado_fiscal: EstadoFiscal | None = None,
    buscar: str | None = Query(None, max_length=100),
    _: Usuario = Depends(usuario_habilitado),
    db: Session = Depends(get_db),
) -> list[ComprobanteEstadoOut]:
    filas = servicio.listar(db, tabla, desde, hasta, estado, estado_fiscal, buscar)
    return [ComprobanteEstadoOut(**_fila_out(f)) for f in filas]


@router.get("/{tabla}/{id_comprobante}", response_model=EstadoComprobanteOut)
def estado(
    tabla: Tabla,
    id_comprobante: int,
    _: Usuario = Depends(usuario_habilitado),
    db: Session = Depends(get_db),
) -> EstadoComprobanteOut:
    fila = servicio.obtener(db, tabla, id_comprobante)
    asiento, contra = servicio.asiento_de(db, fila)
    validaciones = servicio.historial(db, fila)
    diferencias, mensaje = servicio.observaciones(fila, validaciones)
    documento, corregidos = servicio.documento_de(db, fila)
    usuario_documento = db.get(Usuario, documento.id_usuario) if documento else None
    return EstadoComprobanteOut(
        **_fila_out(fila),
        cae=fila.comprobante.cae,
        cae_vencimiento=fila.comprobante.cae_vencimiento,
        asiento=AsientoComprobanteOut(
            id_asiento=asiento.id_asiento,
            numero_asiento=asiento.numero_asiento,
            estado=asiento.estado,
            revertido_por=contra.numero_asiento if contra else None,
        )
        if asiento
        else None,
        documento=DocumentoOrigenOut(
            id_documento=documento.id_documento,
            nombre_archivo=documento.nombre_archivo,
            fecha_carga=documento.fecha_carga,
            fecha_registro=documento.fecha_registro,
            usuario=usuario_documento.email if usuario_documento else None,
            motor_ocr=documento.motor_ocr,
            campos_corregidos=corregidos,
        )
        if documento
        else None,
        observaciones=[DiferenciaOut(**d) for d in diferencias],
        mensaje_fiscal=mensaje,
        validaciones=[validacion_out(db, v) for v in validaciones],
    )
