import type { DiferenciaArca, EstadoFiscal, TablaComprobante, ValidacionArca } from "./arca";
import type { EstadoCompra } from "./compras";
import { api } from "./client";

/** CUU-022: una venta o compra con sus estados contable y fiscal. */
export interface ComprobanteEstado {
  tabla: TablaComprobante;
  id: number;
  tipo_comprobante: string | null;
  numero: string;
  fecha_emision: string | null;
  contraparte: { id: number; cuit: string | null; razon_social: string | null } | null;
  moneda: string | null;
  importe_total: string | null;
  estado: EstadoCompra | null;
  estado_fiscal: EstadoFiscal;
  tiene_cae: boolean;
}

export interface EstadoComprobante extends ComprobanteEstado {
  cae: string | null;
  cae_vencimiento: string | null;
  asiento: { id_asiento: number; numero_asiento: number | null; estado: string | null; revertido_por: number | null } | null;
  documento: {
    id_documento: number;
    nombre_archivo: string | null;
    fecha_carga: string | null;
    fecha_registro: string | null;
    usuario: string | null;
    motor_ocr: string | null;
    campos_corregidos: number;
  } | null;
  /** 5.b: inconsistencias de la última validación. */
  observaciones: DiferenciaArca[];
  mensaje_fiscal: string | null;
  /** Del intento más reciente al más antiguo; vacío si nunca se validó (6.a). */
  validaciones: ValidacionArca[];
}

export interface FiltrosComprobantes {
  tabla?: TablaComprobante;
  desde?: string;
  hasta?: string;
  estado?: EstadoCompra;
  estado_fiscal?: EstadoFiscal;
  buscar?: string;
}

export const comprobantesApi = {
  listar: (filtros: FiltrosComprobantes = {}) => {
    const params = new URLSearchParams();
    for (const [clave, valor] of Object.entries(filtros)) if (valor) params.set(clave, valor);
    const query = params.toString();
    return api<ComprobanteEstado[]>(`/comprobantes${query ? `?${query}` : ""}`);
  },
  estado: (tabla: TablaComprobante, id: number) => api<EstadoComprobante>(`/comprobantes/${tabla}/${id}`),
};
