"""CUU-022 Consultar estado de comprobante (ventas y compras), con el simulador de ARCA."""

import pytest

from app.arca.comprobantes import CAE_TOTAL_DISTINTO
from app.models import (
    Cliente,
    Documento,
    DocumentoCampo,
    EmpresaEmisora,
    EstadoDocumento,
    Proveedor,
    Rol,
)
from app.tiempo import ahora

CAE = "76123456789012"


@pytest.fixture
def base(db):
    db.add(
        EmpresaEmisora(
            id_emisor=1,
            razon_social="Distribuidora Andina S.A.",
            cuit="30-71458213-1",
            condicion_iva="Responsable Inscripto",
        )
    )
    proveedor = Proveedor(
        razon_social="Mayorista del Litoral S.A.",
        cuit="30-70123456-8",
        condicion_iva="Responsable Inscripto",
        activo="1",
    )
    cliente = Cliente(razon_social="Comercial Santa Fe S.R.L.", cuit="30-71234567-1", activo="1")
    db.add_all([proveedor, cliente])
    db.commit()
    return {"proveedor": proveedor.id_proveedor, "cliente": cliente.id_cliente}


@pytest.fixture
def contador(crear_usuario, login):
    crear_usuario("contador@eugenia.com.ar", Rol.CONTADOR)
    return login("contador@eugenia.com.ar")


def _datos_compra(base, **extra):
    return {
        "id_proveedor": base["proveedor"],
        "tipo_comprobante": "Factura A",
        "punto_venta": 3,
        "numero_comprobante": 1520,
        "fecha_emision": "2026-11-05",
        "condicion_compra": "Cuenta Corriente",
        "importe_neto_gravado": "1000.00",
        "importe_iva": "210.00",
        "importe_total": "1210.00",
        "cae": CAE,
        **extra,
    }


def _compra(client, contador, base, **extra):
    r = client.post("/api/compras", headers=contador, json=_datos_compra(base, **extra))
    assert r.status_code == 201, r.text
    return r.json()


def _venta(client, contador, base, **extra):
    datos = {
        "id_cliente": base["cliente"],
        "tipo_comprobante": "Factura A",
        "punto_venta": 1,
        "numero_comprobante": 15,
        "fecha_emision": "2026-11-10",
        "condicion_venta": "Cuenta Corriente",
        "importe_neto_gravado": "1000.00",
        "importe_iva": "210.00",
        "importe_total": "1210.00",
        "cae": CAE,
        **extra,
    }
    r = client.post("/api/ventas", headers=contador, json=datos)
    assert r.status_code == 201, r.text
    return r.json()


def _estado(client, headers, tabla, id_comprobante):
    return client.get(f"/api/comprobantes/{tabla}/{id_comprobante}", headers=headers)


# ---------- Pasos 1-2: listado de comprobantes ----------


def test_lista_ventas_y_compras_de_la_mas_reciente_a_la_mas_antigua(client, contador, base):
    compra = _compra(client, contador, base)
    venta = _venta(client, contador, base)

    r = client.get("/api/comprobantes", headers=contador)
    assert r.status_code == 200, r.text
    filas = r.json()
    assert [(f["tabla"], f["id"]) for f in filas] == [("VENTA", venta["id_venta"]), ("COMPRA", compra["id_compra"])]
    assert filas[0]["contraparte"]["razon_social"] == "Comercial Santa Fe S.R.L."
    assert filas[1]["contraparte"]["razon_social"] == "Mayorista del Litoral S.A."
    assert filas[1]["numero"] == "0003-00001520" and filas[1]["importe_total"] == "1210.00"
    assert filas[1]["estado"] == "PENDIENTE" and filas[1]["estado_fiscal"] == "PENDIENTE"
    assert filas[1]["tiene_cae"] is True


def test_filtros_del_listado(client, contador, base):
    compra = _compra(client, contador, base, cae=CAE_TOTAL_DISTINTO)
    _venta(client, contador, base)
    client.post(f"/api/compras/{compra['id_compra']}/validar-arca", headers=contador)

    def ids(**parametros):
        r = client.get("/api/comprobantes", headers=contador, params=parametros)
        assert r.status_code == 200, r.text
        return [(f["tabla"], f["id"]) for f in r.json()]

    assert ids(tabla="COMPRA") == [("COMPRA", compra["id_compra"])]
    assert ids(estado_fiscal="PENDIENTE_AUDITORIA") == [("COMPRA", compra["id_compra"])]
    assert len(ids(estado_fiscal="PENDIENTE")) == 1
    assert ids(buscar="Litoral") == [("COMPRA", compra["id_compra"])]
    assert ids(buscar="3-1520") == [("COMPRA", compra["id_compra"])]
    assert ids(desde="2026-11-06") == [("VENTA", ids(tabla="VENTA")[0][1])]
    assert ids(estado="CONTABILIZADA") == []
    assert client.get("/api/comprobantes", headers=contador, params={"tabla": "OTRA"}).status_code == 422


# ---------- Pasos 3-7: estado del comprobante ----------


def test_comprobante_pendiente_de_validacion_sin_historial(client, contador, base):  # 5.a y 6.a
    compra = _compra(client, contador, base)
    r = _estado(client, contador, "COMPRA", compra["id_compra"])
    assert r.status_code == 200, r.text
    estado = r.json()
    assert estado["estado_fiscal"] == "PENDIENTE" and estado["validaciones"] == []
    assert estado["observaciones"] == [] and estado["mensaje_fiscal"] is None
    assert estado["asiento"] is None and estado["documento"] is None
    assert estado["cae"] == CAE


def test_comprobante_valido_con_historial(client, contador, base):  # pasos 5-6
    venta = _venta(client, contador, base)
    client.post(f"/api/ventas/{venta['id_venta']}/validar-arca", headers=contador)
    estado = _estado(client, contador, "VENTA", venta["id_venta"]).json()
    assert estado["estado_fiscal"] == "VALIDO" and estado["observaciones"] == []
    assert estado["mensaje_fiscal"]
    (validacion,) = estado["validaciones"]
    assert validacion["estado"] == "VALIDO" and validacion["usuario"] == "contador@eugenia.com.ar"


def test_comprobante_con_observaciones(client, contador, base):  # 5.b
    compra = _compra(client, contador, base, cae=CAE_TOTAL_DISTINTO)
    client.post(f"/api/compras/{compra['id_compra']}/validar-arca", headers=contador)
    estado = _estado(client, contador, "COMPRA", compra["id_compra"]).json()
    assert estado["estado_fiscal"] == "PENDIENTE_AUDITORIA"
    assert estado["observaciones"] == [
        {"campo": "importe_total", "etiqueta": "Importe total", "registrado": "1210.00", "arca": "1310.00"}
    ]
    assert len(estado["validaciones"]) == 1


def test_modificado_despues_de_validar_no_muestra_observaciones_viejas(client, contador, base):
    """Al cambiar los datos fiscales vuelve a pendiente: las diferencias anteriores quedan solo en el historial."""
    compra = _compra(client, contador, base, cae=CAE_TOTAL_DISTINTO)
    client.post(f"/api/compras/{compra['id_compra']}/validar-arca", headers=contador)
    r = client.put(f"/api/compras/{compra['id_compra']}", headers=contador, json=_datos_compra(base, cae=CAE))
    assert r.status_code == 200, r.text

    estado = _estado(client, contador, "COMPRA", compra["id_compra"]).json()
    assert estado["estado_fiscal"] == "PENDIENTE" and estado["observaciones"] == []
    assert estado["validaciones"][0]["diferencias"]


def test_documento_digital_de_origen(client, db, contador, base):  # trazabilidad con CUU-016
    compra = _compra(client, contador, base)
    documento = Documento(
        id_usuario=1,
        nombre_archivo="factura.pdf",
        tabla_asociada="COMPRA",
        id_registro_asociado=compra["id_compra"],
        fecha_carga=ahora(),
        fecha_registro=ahora(),
        operacion="COMPRA",
        estado=EstadoDocumento.REGISTRADO,
        motor_ocr="pdf-texto",
    )
    db.add(documento)
    db.flush()
    db.add_all(
        [
            DocumentoCampo(id_documento=documento.id_documento, campo="total", corregido=True),
            DocumentoCampo(id_documento=documento.id_documento, campo="fecha", corregido=False),
        ]
    )
    db.commit()

    origen = _estado(client, contador, "COMPRA", compra["id_compra"]).json()["documento"]
    assert origen["id_documento"] == documento.id_documento and origen["nombre_archivo"] == "factura.pdf"
    assert origen["campos_corregidos"] == 1 and origen["usuario"] == "contador@eugenia.com.ar"


def test_comprobante_inexistente(client, contador, base):  # 3.a
    r = _estado(client, contador, "VENTA", 999)
    assert r.status_code == 404 and "no existe" in r.json()["detail"]
    assert _estado(client, contador, "RECIBO", 1).status_code == 422


# ---------- Permisos ----------


def test_rol_consulta_puede_ver_el_estado(client, crear_usuario, login, contador, base):
    compra = _compra(client, contador, base)
    crear_usuario("consulta@eugenia.com.ar", Rol.CONSULTA)
    consulta = login("consulta@eugenia.com.ar")
    assert client.get("/api/comprobantes", headers=consulta).status_code == 200
    assert _estado(client, consulta, "COMPRA", compra["id_compra"]).status_code == 200


def test_sin_sesion_no_se_consulta(client, base):
    assert client.get("/api/comprobantes").status_code == 401
    assert client.get("/api/comprobantes/COMPRA/1").status_code == 401
