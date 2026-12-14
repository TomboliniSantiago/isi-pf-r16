"""CUU-022 Consultar estado de comprobante.

Reúne en una sola consulta las ventas y compras registradas (pasos 1-2) y, para el comprobante elegido
(pasos 3-6), su estado contable, su estado fiscal con las observaciones de la última validación (5.b), el
historial de validaciones con ARCA (6; vacío → 6.a) y el comprobante digital del que surgió (CUU-016).

Es de solo lectura: no modifica ni audita nada.
"""

import json
from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AsientoContable,
    Cliente,
    Compra,
    Documento,
    DocumentoCampo,
    EstadoDocumento,
    EstadoFiscal,
    Proveedor,
    ValidacionArca,
    Venta,
)
from app.services import asientos_service, compras_service, validaciones_service, ventas_service
from app.services.validaciones_service import COMPRA, VENTA

Comprobante = Venta | Compra

# Estados fiscales cuya última validación trae inconsistencias para mostrar (5.b).
CON_OBSERVACIONES = {EstadoFiscal.INVALIDO, EstadoFiscal.OBSERVADO, EstadoFiscal.PENDIENTE_AUDITORIA}


@dataclass
class Fila:
    tabla: str
    comprobante: Comprobante
    contraparte: Cliente | Proveedor | None


def listar(
    db: Session,
    tabla: str | None,
    desde: date | None,
    hasta: date | None,
    estado: str | None,
    estado_fiscal: str | None,
    buscar: str | None,
    limite: int = 500,
) -> list[Fila]:
    """Ventas y compras, de la más reciente a la más antigua, con los mismos filtros que sus listados."""
    filas: list[Fila] = []
    if tabla in (None, VENTA):
        ventas = ventas_service.listar(db, desde, hasta, None, estado, buscar, limite, estado_fiscal)
        clientes = {v.id_cliente: db.get(Cliente, v.id_cliente) for v in ventas}
        filas += [Fila(VENTA, v, clientes.get(v.id_cliente)) for v in ventas]
    if tabla in (None, COMPRA):
        compras = compras_service.listar(db, desde, hasta, None, estado, buscar, limite, estado_fiscal)
        proveedores = {c.id_proveedor: db.get(Proveedor, c.id_proveedor) for c in compras}
        filas += [Fila(COMPRA, c, proveedores.get(c.id_proveedor)) for c in compras]
    filas.sort(key=lambda f: (f.comprobante.fecha_emision or date.min, f.tabla, _id(f)), reverse=True)
    return filas[:limite]


def obtener(db: Session, tabla: str, id_comprobante: int) -> Fila:
    """3.a: si no existe, ErrorNegocio 404."""
    comprobante = validaciones_service.obtener_comprobante(db, tabla, id_comprobante)
    if tabla == VENTA:
        return Fila(tabla, comprobante, db.get(Cliente, comprobante.id_cliente))
    return Fila(tabla, comprobante, db.get(Proveedor, comprobante.id_proveedor))


def asiento_de(db: Session, fila: Fila) -> tuple[AsientoContable | None, AsientoContable | None]:
    """El último asiento del comprobante y, si fue revertido, su contra-asiento."""
    servicio = ventas_service if fila.tabla == VENTA else compras_service
    asiento = servicio.asientos_de(db, [_id(fila)]).get(_id(fila))
    if asiento is None:
        return None, None
    return asiento, asientos_service.contra_asientos_de(db, [asiento.id_asiento]).get(asiento.id_asiento)


def historial(db: Session, fila: Fila) -> list[ValidacionArca]:
    return validaciones_service.historial(db, fila.tabla, _id(fila))


def observaciones(fila: Fila, validaciones: list[ValidacionArca]) -> tuple[list[dict], str | None]:
    """5.b: diferencias y mensaje de la última validación respondida, si el estado fiscal actual surge de ella
    (si el comprobante se modificó después, vuelve a PENDIENTE y esas observaciones ya no aplican)."""
    estado = fila.comprobante.estado_fiscal or EstadoFiscal.PENDIENTE
    ultima = next((v for v in validaciones if v.estado != EstadoFiscal.EN_VALIDACION), None)
    if ultima is None or ultima.estado != estado:
        return [], None
    diferencias = json.loads(ultima.diferencias or "[]") if estado in CON_OBSERVACIONES else []
    return diferencias, ultima.mensaje


def documento_de(db: Session, fila: Fila) -> tuple[Documento | None, int]:
    """Comprobante digital (CUU-016) que generó el registro y cuántos de sus campos corrigió el usuario."""
    documento = db.scalars(
        select(Documento)
        .where(
            Documento.tabla_asociada == fila.tabla,
            Documento.id_registro_asociado == _id(fila),
            Documento.estado == EstadoDocumento.REGISTRADO,
        )
        .order_by(Documento.id_documento.desc())
    ).first()
    if documento is None:
        return None, 0
    corregidos = db.scalar(
        select(func.count())
        .select_from(DocumentoCampo)
        .where(DocumentoCampo.id_documento == documento.id_documento, DocumentoCampo.corregido == True)  # noqa: E712 (SQL Server no admite IS 1)
    )
    return documento, corregidos or 0


def _id(fila: Fila) -> int:
    return fila.comprobante.id_venta if fila.tabla == VENTA else fila.comprobante.id_compra
