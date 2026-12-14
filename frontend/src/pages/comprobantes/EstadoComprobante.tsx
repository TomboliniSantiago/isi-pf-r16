import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { etiquetaEstado } from "../../api/asientos";
import type { TablaComprobante } from "../../api/arca";
import { mensajeDeError } from "../../api/client";
import { comprobantesApi, type EstadoComprobante as Estado } from "../../api/comprobantes";
import { etiquetaEstadoCompra } from "../../api/compras";
import { formatearFechaContable, formatearImporte } from "../../api/planCuentas";
import { Alerta } from "../../components/Alerta";
import { Modal } from "../../components/Modal";
import {
  EtiquetaEstadoFiscal,
  HistorialValidaciones,
  TablaDiferencias,
  formatearFechaHora,
} from "../../components/ValidacionArca";
import { CLASE_ESTADO_COMPRA } from "../compras/ComprasPage";

interface Props {
  tabla: TablaComprobante;
  id: number;
  onCerrar: () => void;
}

const MOTOR: Record<string, string> = { "pdf-texto": "texto del PDF", tesseract: "OCR (Tesseract)" };

/** CUU-022 pasos 4-7: estado actual del comprobante, observaciones e historial de validaciones. */
export function EstadoComprobante({ tabla, id, onCerrar }: Props) {
  const [estado, setEstado] = useState<Estado | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    comprobantesApi
      .estado(tabla, id)
      .then(setEstado)
      .catch((err) => setError(mensajeDeError(err))); // 3.a: el comprobante no existe
  }, [tabla, id]);

  const operacion = tabla === "COMPRA" ? "Compra" : "Venta";
  const enlaceComprobante = tabla === "COMPRA" ? `/compras?compra=${id}` : `/ventas?venta=${id}`;

  return (
    <Modal
      titulo={estado ? `${operacion} ${estado.tipo_comprobante ?? ""} ${estado.numero}` : "Estado del comprobante"}
      onCerrar={onCerrar}
      ancho
      pie={
        <button type="button" className="boton boton-secundario" onClick={onCerrar}>
          Cerrar
        </button>
      }
    >
      {error && <Alerta tipo="error">{error}</Alerta>}
      {!estado && !error && <p className="texto-secundario">Cargando…</p>}
      {estado && (
        <>
          <dl className="ficha ficha-doble">
            <dt>{tabla === "COMPRA" ? "Proveedor" : "Cliente"}</dt>
            <dd>
              {estado.contraparte?.razon_social ?? "—"}{" "}
              <span className="texto-secundario">{estado.contraparte?.cuit}</span>
            </dd>
            <dt>Fecha de emisión</dt>
            <dd>{formatearFechaContable(estado.fecha_emision)}</dd>
            <dt>Total</dt>
            <dd>
              <strong>{formatearImporte(estado.importe_total ?? 0)}</strong>
            </dd>
            <dt>CAE</dt>
            <dd>{estado.cae ?? "—"}</dd>
          </dl>

          <h3 className="subtitulo">Estado actual</h3>
          <dl className="ficha">
            <dt>Registro</dt>
            <dd>
              {estado.documento ? (
                <>
                  Cargado desde el comprobante digital{" "}
                  <Link to={`/comprobantes-digitales?documento=${estado.documento.id_documento}`}>
                    {estado.documento.nombre_archivo ?? `N° ${estado.documento.id_documento}`}
                  </Link>{" "}
                  ({MOTOR[estado.documento.motor_ocr ?? ""] ?? "carga manual"}) por {estado.documento.usuario ?? "—"}
                  {estado.documento.fecha_registro && <> el {formatearFechaHora(estado.documento.fecha_registro)}</>}.{" "}
                  {estado.documento.campos_corregidos > 0
                    ? `El usuario corrigió ${estado.documento.campos_corregidos} ${
                        estado.documento.campos_corregidos === 1 ? "campo" : "campos"
                      } extraídos.`
                    : "Sin correcciones a los datos extraídos."}
                </>
              ) : (
                "Registro manual."
              )}
            </dd>
            <dt>Contabilización</dt>
            <dd>
              <span className={`etiqueta ${CLASE_ESTADO_COMPRA[estado.estado ?? ""] ?? "etiqueta-neutra"}`}>
                {etiquetaEstadoCompra(estado.estado)}
              </span>{" "}
              {estado.asiento ? (
                <>
                  Asiento N° {estado.asiento.numero_asiento} · {etiquetaEstado(estado.asiento.estado)}
                  {estado.asiento.revertido_por && <> · revertido por el asiento N° {estado.asiento.revertido_por}</>}
                  {" · "}
                  <Link to="/libro-diario">Ver en el Libro Diario</Link>
                </>
              ) : (
                <span className="texto-secundario">Sin asiento contable.</span>
              )}
            </dd>
            <dt>Validación con ARCA</dt>
            <dd>
              <EtiquetaEstadoFiscal estado={estado.estado_fiscal} />{" "}
              {estado.mensaje_fiscal && <span className="texto-secundario">{estado.mensaje_fiscal}</span>}
              {!estado.tiene_cae && <span className="texto-secundario">Sin CAE cargado.</span>}
            </dd>
          </dl>

          {estado.observaciones.length > 0 && (
            <>
              <Alerta tipo="aviso">Inconsistencias detectadas en la última validación con ARCA:</Alerta>
              <TablaDiferencias diferencias={estado.observaciones} />
            </>
          )}

          <h3 className="subtitulo">Historial de validaciones</h3>
          {estado.validaciones.length > 0 ? (
            <HistorialValidaciones historial={estado.validaciones} />
          ) : (
            <p className="texto-secundario">El comprobante aún no fue validado con ARCA.</p>
          )}

          <p>
            <Link to={enlaceComprobante}>Ver la {operacion.toLowerCase()} completa y su asiento</Link>
          </p>
        </>
      )}
    </Modal>
  );
}
