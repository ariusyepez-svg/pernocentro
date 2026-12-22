"""Consultas de los reportes (capa data: solo SQL, sin reglas de negocio).

Todas reciben la conexión `conn` y fechas 'AAAA-MM-DD' (ambas incluidas).
`formato` es el formato de strftime del periodo: '%Y-%m-%d' (día) o '%Y-%m' (mes).
"""


def ventas_por_periodo(conn, desde, hasta, formato):
    """Cantidad de ventas y total vendido por periodo."""
    filas = conn.execute(
        "SELECT strftime(?, v.fecha) AS periodo, COUNT(*) AS cantidad_ventas, "
        "ROUND(SUM(v.total), 2) AS total "
        "FROM ventas v "
        "WHERE date(v.fecha) >= ? AND date(v.fecha) <= ? "
        "GROUP BY periodo ORDER BY periodo",
        (formato, desde, hasta),
    )
    return [dict(fila) for fila in filas]


def productos_mas_vendidos(conn, desde, hasta, categoria=None):
    """Unidades vendidas e importe por producto, de mayor a menor."""
    sql = (
        "SELECT p.codigo, p.nombre, p.categoria, "
        "SUM(d.cantidad) AS unidades, ROUND(SUM(d.subtotal), 2) AS importe "
        "FROM detalle_venta d "
        "JOIN ventas v ON v.id = d.venta_id "
        "JOIN productos p ON p.id = d.producto_id "
        "WHERE date(v.fecha) >= ? AND date(v.fecha) <= ?"
    )
    parametros = [desde, hasta]
    if categoria:
        sql += " AND p.categoria = ?"
        parametros.append(categoria)
    sql += " GROUP BY p.id ORDER BY unidades DESC, importe DESC, p.codigo"
    return [dict(fila) for fila in conn.execute(sql, parametros)]


def ganancias_por_periodo(conn, desde, hasta, formato):
    """Ingresos, costo y ganancia por periodo.

    ganancia = suma((precio_unitario - precio_compra) x cantidad), con el
    precio_compra que tiene el producto en este momento.
    """
    filas = conn.execute(
        "SELECT strftime(?, v.fecha) AS periodo, "
        "ROUND(SUM(d.subtotal), 2) AS ingresos, "
        "ROUND(SUM(COALESCE(p.precio_compra, 0) * d.cantidad), 2) AS costo, "
        "ROUND(SUM((d.precio_unitario - COALESCE(p.precio_compra, 0)) * d.cantidad), 2) AS ganancia "
        "FROM detalle_venta d "
        "JOIN ventas v ON v.id = d.venta_id "
        "JOIN productos p ON p.id = d.producto_id "
        "WHERE date(v.fecha) >= ? AND date(v.fecha) <= ? "
        "GROUP BY periodo ORDER BY periodo",
        (formato, desde, hasta),
    )
    return [dict(fila) for fila in filas]