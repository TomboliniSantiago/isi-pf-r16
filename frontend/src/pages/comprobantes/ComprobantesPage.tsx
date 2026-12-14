import { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { ESTADOS_FISCALES, type EstadoFiscal, type TablaComprobante } from "../../api/arca";
import { mensajeDeError } from "../../api/client";
import { comprobantesApi, type ComprobanteEstado } from "../../api/comprobantes";
import { ESTADOS_COMPRA, etiquetaEstadoCompra, type EstadoCompra } from "../../api/compras";
import { formatearFechaContable, formatearImporte } from "../../api/planCuentas";
import { Alerta } from "../../components/Alerta";
import { EtiquetaEstadoFiscal } from "../../components/ValidacionArca";
import { CLASE_ESTADO_COMPRA } from "../compras/ComprasPage";
import { EstadoComprobante } from "./EstadoComprobante";

/**
 * CUU-022 Consultar estado de comprobante: ventas y compras con su estado contable y su validación con ARCA.
 * Admite ?tabla=COMPRA&id=5 para abrir directamente un comprobante.
 */
export function ComprobantesPage() {
  const [parametros, setParametros] = useSearchParams();
  const [comprobantes, setComprobantes] = useState<ComprobanteEstado[]>([]);
  const [cargando, setCargando] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [textoBusqueda, setTextoBusqueda] = useState("");
  const [buscar, setBuscar] = useState("");
  const [tabla, setTabla] = useState<TablaComprobante | "">("");
  const [desde, setDesde] = useState("");
  const [hasta, setHasta] = useState("");
  const [estado, setEstado] = useState<EstadoCompra | "">("");
  const [estadoFiscal, setEstadoFiscal] = useState<EstadoFiscal | "">(
    () => (parametros.get("estado_fiscal") as EstadoFiscal | null) ?? "",
  );
  const [seleccion, setSeleccion] = useState<{ tabla: TablaComprobante; id: number } | null>(() => {
    const t = parametros.get("tabla");
    const id = Number(parametros.get("id"));
    return (t === "COMPRA" || t === "VENTA") && id ? { tabla: t, id } : null;
  });
  const ultimaConsulta = useRef(0);

  useEffect(() => {
    const t = setTimeout(() => setBuscar(textoBusqueda.trim()), 300);
    return () => clearTimeout(t);
  }, [textoBusqueda]);

  const cargar = useCallback(async () => {
    const consulta = ++ultimaConsulta.current;
    setCargando(true);
    try {
      const resultado = await comprobantesApi.listar({
        tabla: tabla || undefined,
        desde: desde || undefined,
        hasta: hasta || undefined,
        estado: estado || undefined,
        estado_fiscal: estadoFiscal || undefined,
        buscar: buscar || undefined,
      });
      if (consulta === ultimaConsulta.current) {
        setComprobantes(resultado);
        setError(null);
      }
    } catch (err) {
      if (consulta === ultimaConsulta.current) setError(mensajeDeError(err));
    } finally {
      if (consulta === ultimaConsulta.current) setCargando(false);
    }
  }, [tabla, desde, hasta, estado, estadoFiscal, buscar]);

  useEffect(() => {
    void cargar();
  }, [cargar]);

  function cerrar() {
    setSeleccion(null);
    if (parametros.has("tabla") || parametros.has("id")) setParametros({}, { replace: true });
  }

  return (
    <>
      <div className="encabezado-pagina">
        <div>
          <h1>Estado de comprobantes</h1>
          <p className="texto-secundario">
            Ventas y compras registradas con su contabilización y su validación con ARCA.
          </p>
        </div>
      </div>

      <section className="tarjeta tarjeta-tabla">
        <div className="filtros filtros-comprobantes">
          <label className="campo campo-busqueda">
            <span>Buscar</span>
            <input
              type="search"
              placeholder="Cliente, proveedor o número (0001-00000123)"
              value={textoBusqueda}
              onChange={(e) => setTextoBusqueda(e.target.value)}
            />
          </label>
          <label className="campo">
            <span>Operación</span>
            <select value={tabla} onChange={(e) => setTabla(e.target.value as TablaComprobante | "")}>
              <option value="">Todas</option>
              <option value="VENTA">Ventas</option>
              <option value="COMPRA">Compras</option>
            </select>
          </label>
          <label className="campo">
            <span>Desde</span>
            <input type="date" value={desde} onChange={(e) => setDesde(e.target.value)} />
          </label>
          <label className="campo">
            <span>Hasta</span>
            <input type="date" value={hasta} onChange={(e) => setHasta(e.target.value)} />
          </label>
          <label className="campo">
            <span>Contabilización</span>
            <select value={estado} onChange={(e) => setEstado(e.target.value as EstadoCompra | "")}>
              <option value="">Todos</option>
              {ESTADOS_COMPRA.map((e) => (
                <option key={e.valor} value={e.valor}>
                  {e.etiqueta}
                </option>
              ))}
            </select>
          </label>
          <label className="campo">
            <span>Validación ARCA</span>
            <select value={estadoFiscal} onChange={(e) => setEstadoFiscal(e.target.value as EstadoFiscal | "")}>
              <option value="">Todos</option>
              {ESTADOS_FISCALES.map((e) => (
                <option key={e.valor} value={e.valor}>
                  {e.etiqueta}
                </option>
              ))}
            </select>
          </label>
        </div>

        {error && <Alerta tipo="error">{error}</Alerta>}

        <div className="tabla-contenedor">
          <table className="tabla">
            <thead>
              <tr>
                <th>Fecha</th>
                <th>Operación</th>
                <th>Comprobante</th>
                <th>Cliente / proveedor</th>
                <th className="col-importe">Total</th>
                <th>Contabilización</th>
                <th>Validación ARCA</th>
                <th className="col-acciones">Acciones</th>
              </tr>
            </thead>
            <tbody>
              {comprobantes.map((c) => (
                <tr key={`${c.tabla}-${c.id}`}>
                  <td>{formatearFechaContable(c.fecha_emision)}</td>
                  <td>{c.tabla === "COMPRA" ? "Compra" : "Venta"}</td>
                  <td className="codigo-cuenta">
                    {c.tipo_comprobante?.replace("Factura ", "FC ")} {c.numero}
                  </td>
                  <td className="celda-principal">{c.contraparte?.razon_social ?? "—"}</td>
                  <td className="col-importe">{formatearImporte(c.importe_total ?? 0)}</td>
                  <td>
                    <span className={`etiqueta ${CLASE_ESTADO_COMPRA[c.estado ?? ""] ?? "etiqueta-neutra"}`}>
                      {etiquetaEstadoCompra(c.estado)}
                    </span>
                  </td>
                  <td>
                    <EtiquetaEstadoFiscal estado={c.estado_fiscal} />
                  </td>
                  <td className="col-acciones">
                    <div className="acciones">
                      <button
                        type="button"
                        className="boton-enlace"
                        onClick={() => setSeleccion({ tabla: c.tabla, id: c.id })}
                      >
                        Ver estado
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {!cargando && comprobantes.length === 0 && (
                <tr>
                  <td colSpan={8} className="tabla-vacia">
                    No hay comprobantes que coincidan con los filtros.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
          {cargando && <div className="tabla-cargando">Cargando…</div>}
        </div>
      </section>

      {seleccion && <EstadoComprobante tabla={seleccion.tabla} id={seleccion.id} onCerrar={cerrar} />}
    </>
  );
}
