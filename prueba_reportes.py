"""Prueba de los reportes (ventas por periodo, más vendidos, ganancias y stock crítico).

Usa la base real, pero hace una copia antes y la restaura al terminar.
Ejecutar:  python prueba_reportes.py
"""
import shutil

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


def poner_fecha(venta_id, fecha):
    conn = obtener_conexion()
    with conn:
        conn.execute("UPDATE ventas SET fecha = ? WHERE id = ?", (fecha, venta_id))
    conn.close()


def debe_fallar(funcion, clase, texto):
    try:
        funcion()
    except clase as error:
        assert texto in str(error), f"mensaje inesperado: {error}"
        return
    raise AssertionError(f"debía fallar: {texto}")


def casi(a, b):
    return abs(a - b) < 0.005


try:
    admin, vendedor = usuario("admin"), usuario("vendedor")
    prn1, tue1, ara1 = producto("PRN-001"), producto("TUE-001"), producto("ARA-001")

    # Ventas de prueba con fechas de 2019 (así no se mezclan con tus ventas reales)
    v1 = ventas.registrar_venta(vendedor, [
        {"producto_id": prn1["id"], "cantidad": 3}, {"producto_id": tue1["id"], "cantidad": 2}])
    v2 = ventas.registrar_venta(admin, [{"producto_id": prn1["id"], "cantidad": 1}])
    v3 = ventas.registrar_venta(vendedor, [
        {"producto_id": ara1["id"], "cantidad": 4}, {"producto_id": tue1["id"], "cantidad": 5}])
    poner_fecha(v1["venta_id"], "2019-03-05 10:00:00")
    poner_fecha(v2["venta_id"], "2019-03-20 15:30:00")
    poner_fecha(v3["venta_id"], "2019-04-02 09:15:00")
    # totales esperados: v1 = 3x0.50 + 2x0.20 = 1.90 ; v2 = 0.50 ; v3 = 4 x precio ARA-001 + 5 x 0.20
    t3 = round(4 * ara1["precio_venta"] + 5 * tue1["precio_venta"], 2)
    assert v1["total"] == 1.90 and v2["total"] == 0.50 and casi(v3["total"], t3)

    # 1. Ventas por periodo
    r = ventas.reporte_ventas_por_periodo(admin, "2019-03-01", "2019-04-30", "mes")
    assert [(f["periodo"], f["cantidad_ventas"]) for f in r["filas"]] == [("2019-03", 2), ("2019-04", 1)], r
    assert casi(r["filas"][0]["total"], 2.40) and casi(r["filas"][1]["total"], t3)
    assert r["total_ventas"] == 3 and casi(r["total_importe"], 2.40 + t3)
    r = ventas.reporte_ventas_por_periodo(admin, "2019-03-01", "2019-04-30", "dia")
    assert [f["periodo"] for f in r["filas"]] == ["2019-03-05", "2019-03-20", "2019-04-02"]
    r = ventas.reporte_ventas_por_periodo(admin, "2019-03-20", "2019-03-20", "dia")   # un solo día (borde)
    assert len(r["filas"]) == 1 and r["total_ventas"] == 1 and casi(r["total_importe"], 0.50)
    r = ventas.reporte_ventas_por_periodo(admin, "2030-01-01", "2030-12-31", "mes")   # sin datos
    assert r["filas"] == [] and r["total_ventas"] == 0 and r["total_importe"] == 0
    print("1. Ventas por periodo (día, mes, borde y sin datos): OK")

    # 2. Productos más vendidos (orden y filtro por categoría)
    r = ventas.reporte_productos_mas_vendidos(admin, "2019-03-01", "2019-04-30")
    codigos = [f["codigo"] for f in r["filas"]]
    assert codigos == ["TUE-001", "ARA-001", "PRN-001"], codigos      # 7 u., 4 u. (mayor importe), 4 u.
    assert [f["unidades"] for f in r["filas"]] == [7, 4, 4] and r["total_unidades"] == 15
    assert casi(r["total_importe"], 2.40 + t3)
    r = ventas.reporte_productos_mas_vendidos(admin, "2019-03-01", "2019-04-30", ara1["categoria"])
    assert all(f["categoria"] == ara1["categoria"] for f in r["filas"]) and "ARA-001" in [f["codigo"] for f in r["filas"]]
    r = ventas.reporte_productos_mas_vendidos(admin, "2019-04-01", "2019-04-30")      # solo diciembre
    assert sorted(f["codigo"] for f in r["filas"]) == ["ARA-001", "TUE-001"] and r["total_unidades"] == 9
    print("2. Más vendidos (orden, categoría y fechas): OK")

    # 3. Ganancias = suma((precio_unitario - precio_compra) x cantidad)
    r = ventas.reporte_ganancias_por_periodo(admin, "2019-03-01", "2019-04-30", "mes")
    esp_nov = 3 * (prn1["precio_venta"] - prn1["precio_compra"]) + 2 * (tue1["precio_venta"] - tue1["precio_compra"]) \
        + 1 * (prn1["precio_venta"] - prn1["precio_compra"])
    esp_dic = 4 * (ara1["precio_venta"] - ara1["precio_compra"]) + 5 * (tue1["precio_venta"] - tue1["precio_compra"])
    assert casi(r["filas"][0]["ganancia"], esp_nov) and casi(r["filas"][1]["ganancia"], esp_dic), r
    assert casi(r["ganancia"], esp_nov + esp_dic)
    assert casi(r["ingresos"] - r["costo"], r["ganancia"])
    print(f"3. Ganancias (mar S/ {esp_nov:.2f}, abr S/ {esp_dic:.2f}): OK")

    # 4. Stock crítico: lo que devuelve debe coincidir con la base, el más urgente primero
    esperados = {f["codigo"] for f in consulta(
        "SELECT codigo FROM productos WHERE activo = 1 AND stock <= stock_minimo")}
    criticos = inv.stock_critico(admin)
    cods = [p["codigo"] for p in criticos]
    assert set(cods) == esperados, (cods, esperados)
    assert all(p["stock"] <= p["stock_minimo"] for p in criticos)
    # dejamos un producto agotado (stock 0) y debe salir primero con estado "Agotado"
    conn = obtener_conexion()
    with conn:
        conn.execute("UPDATE productos SET stock = 0 WHERE codigo = 'PRN-004'")
    conn.close()
    criticos = inv.stock_critico(admin)
    assert criticos[0]["codigo"] == "PRN-004" and criticos[0]["estado"] == "Agotado", criticos[0]
    diferencias = [p["stock"] - p["stock_minimo"] for p in criticos]
    assert diferencias == sorted(diferencias)
    assert all(p["estado"] in ("Agotado", "Bajo") for p in criticos)
    print(f"4. Stock crítico ({len(criticos)} producto(s), el agotado primero): OK")

    # 5. Validaciones y permisos
    debe_fallar(lambda: ventas.reporte_ventas_por_periodo(admin, "2026-12-31", "2026-01-01", "dia"), ErrorVenta, "no puede ser posterior")
    debe_fallar(lambda: ventas.reporte_ventas_por_periodo(admin, "", "2026-01-01", "dia"), ErrorVenta, "Indica las fechas")
    debe_fallar(lambda: ventas.reporte_ventas_por_periodo(admin, "2026-01-01", "2026-12-31", "año"), ErrorVenta, "por día o por mes")
    for llamada in (
        lambda: ventas.reporte_ventas_por_periodo(vendedor, "2026-01-01", "2026-12-31", "dia"),
        lambda: ventas.reporte_productos_mas_vendidos(vendedor, "2026-01-01", "2026-12-31"),
        lambda: ventas.reporte_ganancias_por_periodo(vendedor, "2026-01-01", "2026-12-31", "dia"),
        lambda: inv.stock_critico(vendedor),
    ):
        debe_fallar(llamada, PermisoDenegado, "No tienes permiso")
    print("5. Validaciones y permisos (el vendedor no puede ver reportes): OK")

    print("\nTODO BIEN: los reportes funcionan.")
finally:
    shutil.copy2(RUTA + ".respaldo", RUTA)   # restaura la base como estaba
    print("(base restaurada)")