"""Prueba de la lógica de ventas.

Usa la base real, pero hace una copia antes y la restaura al terminar.
"""
import os
import shutil
from unittest import mock

from app.data import ventas_repo
from app.data.conexion import obtener_conexion
from app.logic import inventario_service as inv
from app.logic import ventas_service as ventas
from app.logic.permisos import PermisoDenegado
from app.logic.ventas_service import ErrorVenta

RUTA = "pernocentro.db"
shutil.copy2(RUTA, RUTA + ".respaldo")  # copia de seguridad antes de probar


def consulta(sql, parametros=()):
    conn = obtener_conexion()
    filas = conn.execute(sql, parametros).fetchall()
    conn.close()
    return filas


def usuario(nombre):
    fila = consulta("SELECT id, rol FROM usuarios WHERE nombre_usuario = ?", (nombre,))[0]
    return {"id": fila["id"], "rol": fila["rol"]}


def producto(codigo):
    return dict(consulta("SELECT * FROM productos WHERE codigo = ?", (codigo,))[0])


def debe_fallar(funcion, clase, texto):
    try:
        funcion()
    except clase as error:
        assert texto in str(error), f"mensaje inesperado: {error}"
        return
    raise AssertionError(f"debía fallar: {texto}")


def contar(tabla):
    return consulta(f"SELECT COUNT(*) AS n FROM {tabla}")[0]["n"]


try:
    admin, vendedor = usuario("admin"), usuario("vendedor")
    p1, p2 = producto("PRN-001"), producto("TUE-001")

    # 1. Venta simple: guarda cabecera, detalle, descuenta stock y registra salidas
    r = ventas.registrar_venta(vendedor, [
        {"producto_id": p1["id"], "cantidad": 3},   # 3 x 0.50 = 1.50
        {"producto_id": p2["id"], "cantidad": 2},   # 2 x 0.20 = 0.40
    ])
    assert r["total"] == 1.90, r
    venta = dict(consulta("SELECT * FROM ventas WHERE id = ?", (r["venta_id"],))[0])
    assert venta["total"] == 1.90 and venta["usuario_id"] == vendedor["id"]
    detalle = consulta("SELECT * FROM detalle_venta WHERE venta_id = ?", (r["venta_id"],))
    assert len(detalle) == 2 and sum(d["subtotal"] for d in detalle) == 1.90
    assert producto("PRN-001")["stock"] == p1["stock"] - 3
    assert producto("TUE-001")["stock"] == p2["stock"] - 2
    salidas = consulta("SELECT * FROM movimientos_inventario WHERE referencia = ?", (f"venta {r['venta_id']}",))
    assert len(salidas) == 2 and all(s["tipo"] == "salida" and s["usuario_id"] == vendedor["id"] for s in salidas)
    print("1. Venta simple (cabecera, detalle, stock y movimientos): OK")

    # 2. Producto repetido: se suman las cantidades
    antes = producto("PRN-001")["stock"]
    r = ventas.registrar_venta(admin, [
        {"producto_id": p1["id"], "cantidad": 1},
        {"producto_id": p1["id"], "cantidad": 2},
    ])
    detalle = consulta("SELECT * FROM detalle_venta WHERE venta_id = ?", (r["venta_id"],))
    assert len(detalle) == 1 and detalle[0]["cantidad"] == 3 and r["total"] == 1.50
    assert producto("PRN-001")["stock"] == antes - 3
    # y la suma se valida contra el stock: 100 + 60 > 150
    p3 = producto("PRN-002")
    debe_fallar(lambda: ventas.registrar_venta(vendedor, [
        {"producto_id": p3["id"], "cantidad": 100}, {"producto_id": p3["id"], "cantidad": 60},
    ]), ErrorVenta, "Stock insuficiente")
    assert producto("PRN-002")["stock"] == 150
    print("2. Producto repetido (se suman y se validan): OK")

    # 3. Validaciones: no se guarda nada
    ventas_antes, detalle_antes = contar("ventas"), contar("detalle_venta")
    debe_fallar(lambda: ventas.registrar_venta(vendedor, []), ErrorVenta, "no tiene productos")
    debe_fallar(lambda: ventas.registrar_venta(vendedor, [{"producto_id": p1["id"], "cantidad": 0}]), ErrorVenta, "mayor que cero")
    debe_fallar(lambda: ventas.registrar_venta(vendedor, [{"producto_id": p1["id"], "cantidad": -2}]), ErrorVenta, "mayor que cero")
    debe_fallar(lambda: ventas.registrar_venta(vendedor, [{"producto_id": p1["id"], "cantidad": "abc"}]), ErrorVenta, "número entero")
    debe_fallar(lambda: ventas.registrar_venta(vendedor, [{"producto_id": p1["id"], "cantidad": 2.5}]), ErrorVenta, "número entero")
    debe_fallar(lambda: ventas.registrar_venta(vendedor, [{"producto_id": 99999, "cantidad": 1}]), ErrorVenta, "no existe")
    tor4 = producto("TOR-004")                                  # stock 5
    debe_fallar(lambda: ventas.registrar_venta(vendedor, [{"producto_id": tor4["id"], "cantidad": 6}]), ErrorVenta, "disponible 5, solicitado 6")
    assert (contar("ventas"), contar("detalle_venta")) == (ventas_antes, detalle_antes)
    print("3. Validaciones (no se guarda nada): OK")

    # 4. Rollback real: si falla a la mitad, se deshace TODO
    stock1, stock2 = producto("PRN-003")["stock"], producto("TUE-002")["stock"]
    ids = (producto("PRN-003")["id"], producto("TUE-002")["id"])
    movimientos_antes = contar("movimientos_inventario")
    real = ventas_repo.descontar_stock
    llamadas = []

    def falla_en_la_segunda(conn, producto_id, cantidad):
        llamadas.append(producto_id)
        if len(llamadas) == 2:
            return False                                        # simula un problema en el 2.º producto
        return real(conn, producto_id, cantidad)

    with mock.patch.object(ventas_repo, "descontar_stock", falla_en_la_segunda):
        debe_fallar(lambda: ventas.registrar_venta(vendedor, [
            {"producto_id": ids[0], "cantidad": 4}, {"producto_id": ids[1], "cantidad": 4},
        ]), ErrorVenta, "Stock insuficiente")
    assert producto("PRN-003")["stock"] == stock1 and producto("TUE-002")["stock"] == stock2
    assert contar("ventas") == ventas_antes and contar("detalle_venta") == detalle_antes
    assert contar("movimientos_inventario") == movimientos_antes
    print("4. Rollback (si falla a la mitad no queda nada): OK")

    # 5. Cálculo exacto de decimales
    assert ventas.calcular_subtotal(0.1, 3) == 0.30
    assert ventas.calcular_total([0.10, 0.20]) == 0.30
    assert ventas.calcular_subtotal(1.005, 1) == 1.01           # redondeo comercial
    print("5. Cálculo de decimales: OK")

    # 6. Permisos y productos eliminados
    debe_fallar(lambda: ventas.registrar_venta({"id": 1, "rol": "otro"}, [{"producto_id": p1["id"], "cantidad": 1}]), PermisoDenegado, "permiso")
    p4 = producto("ARA-003")
    inv.eliminar_producto(admin, p4["id"])
    debe_fallar(lambda: ventas.registrar_venta(vendedor, [{"producto_id": p4["id"], "cantidad": 1}]), ErrorVenta, "eliminado")
    print("6. Permisos y producto eliminado: OK")

finally:
    shutil.copy2(RUTA + ".respaldo", RUTA)  # deja la base como estaba
    os.remove(RUTA + ".respaldo")
    print("Base de datos restaurada.")