"""Prueba del historial de entradas de stock.

Usa la base real, pero hace una copia antes y la restaura al terminar.
Ejecutar:  python prueba_entradas.py
"""
import shutil

from app.data.conexion import obtener_conexion
from app.logic import inventario_service as inv
from app.logic.inventario_service import ErrorInventario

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


def poner_fecha(movimiento_id, fecha):
    conn = obtener_conexion()
    with conn:
        conn.execute("UPDATE movimientos_inventario SET fecha = ? WHERE id = ?", (fecha, movimiento_id))
    conn.close()


def ultimo_movimiento():
    return consulta("SELECT MAX(id) AS id FROM movimientos_inventario")[0]["id"]


def debe_fallar(funcion, clase, texto):
    try:
        funcion()
    except clase as error:
        assert texto in str(error), f"mensaje inesperado: {error}"
        return
    raise AssertionError(f"debía fallar: {texto}")


try:
    admin, vendedor = usuario("admin"), usuario("vendedor")
    prn1, tue1 = producto("PRN-001"), producto("TUE-001")

    # Entradas de prueba con fechas de 2019 (así no se mezclan con tus datos reales)
    inv.registrar_entrada(admin, prn1["id"], 50, "compra al proveedor")
    m1 = ultimo_movimiento(); poner_fecha(m1, "2019-03-05 09:00:00")
    inv.registrar_entrada(vendedor, tue1["id"], 20, "")
    m2 = ultimo_movimiento(); poner_fecha(m2, "2019-03-20 16:45:00")
    inv.registrar_entrada(admin, prn1["id"], 10, "reposición")
    m3 = ultimo_movimiento(); poner_fecha(m3, "2019-04-02 11:30:00")
    # una salida en esas fechas: NO debe aparecer en el historial de entradas
    conn = obtener_conexion()
    with conn:
        conn.execute(
            "INSERT INTO movimientos_inventario (producto_id, tipo, cantidad, fecha, usuario_id, referencia) "
            "VALUES (?, 'salida', 3, '2019-03-10 10:00:00', ?, 'venta de prueba')", (prn1["id"], admin["id"]))
    conn.close()

    # 1. Todas las entradas del periodo, de la más reciente a la más antigua
    r = inv.listar_entradas(admin, "2019-03-01", "2019-04-30")
    assert [f["id"] for f in r["filas"]] == [m3, m2, m1], r
    assert r["total_entradas"] == 3 and r["total_unidades"] == 80
    f = r["filas"][2]
    assert f["codigo"] == "PRN-001" and f["cantidad"] == 50 and f["referencia"] == "compra al proveedor"
    assert f["nombre_usuario"] == "admin" and f["fecha"] == "2019-03-05 09:00:00"
    assert r["filas"][1]["referencia"] == "entrada de stock"          # motivo por defecto
    assert r["filas"][1]["nombre_usuario"] == "vendedor"              # quién la registró
    print("1. Entradas del periodo (orden, datos, motivo y usuario; sin salidas): OK")

    # 2. Filtros por fechas y por producto
    r = inv.listar_entradas(admin, "2019-04-01", "2019-04-30")
    assert [f["id"] for f in r["filas"]] == [m3] and r["total_unidades"] == 10
    r = inv.listar_entradas(admin, "2019-03-20", "2019-03-20")        # un solo día (borde)
    assert [f["id"] for f in r["filas"]] == [m2]
    r = inv.listar_entradas(admin, "2019-03-01", "2019-04-30", "PRN-001")
    assert [f["id"] for f in r["filas"]] == [m3, m1] and r["total_unidades"] == 60
    r = inv.listar_entradas(admin, "2019-03-01", "2019-04-30", "tuerca")   # por nombre
    assert [f["id"] for f in r["filas"]] == [m2]
    r = inv.listar_entradas(admin, "2019-03-01", "2019-04-30", "%")        # el % no es comodín
    assert r["filas"] == []
    r = inv.listar_entradas(admin, "2030-01-01", "2030-12-31")
    assert r["filas"] == [] and r["total_unidades"] == 0
    print("2. Filtros por fechas y producto (borde, nombre, comodín y sin datos): OK")

    # 3. El stock inicial también cuenta como entrada
    inv.registrar_producto(admin, {
        "codigo": "TST-001", "nombre": "Producto de prueba", "categoria": "Pruebas", "medida": "1",
        "stock": 7, "stock_minimo": 1, "precio_compra": 1, "precio_venta": 2})
    r = inv.listar_entradas(admin, "2000-01-01", "2100-01-01", "TST-001")
    assert len(r["filas"]) == 1 and r["filas"][0]["cantidad"] == 7 and r["filas"][0]["referencia"] == "stock inicial"
    print("3. El stock inicial de un producto nuevo aparece como entrada: OK")

    # 4. Permisos y validaciones
    assert inv.listar_entradas(vendedor, "2019-03-01", "2019-04-30")["total_entradas"] == 3   # el vendedor también la ve
    debe_fallar(lambda: inv.listar_entradas(admin, "2019-05-01", "2019-01-01"), ErrorInventario, "no puede ser posterior")
    debe_fallar(lambda: inv.listar_entradas(admin, "", "2019-01-01"), ErrorInventario, "Indica las fechas")
    print("4. Permisos y validaciones: OK")

    print("\nTODO BIEN: el historial de entradas funciona.")
finally:
    shutil.copy2(RUTA + ".respaldo", RUTA)   # restaura la base como estaba
    print("(base restaurada)")
    