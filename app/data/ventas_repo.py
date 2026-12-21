"""Acceso a datos de ventas (capa data: solo SQL).

Las funciones reciben la conexión `conn`; la transacción la controla la capa logic.
"""


def insertar_venta(conn, usuario_id, total):
    """Crea la cabecera de la venta con la fecha en hora local. Devuelve el id."""
    cursor = conn.execute(
        "INSERT INTO ventas (fecha, usuario_id, total) "
        "VALUES (datetime('now', 'localtime'), ?, ?)",
        (usuario_id, total),
    )
    return cursor.lastrowid


def insertar_detalle(conn, venta_id, producto_id, cantidad, precio_unitario, subtotal):
    """Guarda una línea de la venta (producto, cantidad, precio y subtotal)."""
    conn.execute(
        "INSERT INTO detalle_venta "
        "(venta_id, producto_id, cantidad, precio_unitario, subtotal) "
        "VALUES (?, ?, ?, ?, ?)",
        (venta_id, producto_id, cantidad, precio_unitario, subtotal),
    )


def descontar_stock(conn, producto_id, cantidad):
    """Resta stock solo si alcanza. Devuelve True si se pudo descontar."""
    cursor = conn.execute(
        "UPDATE productos SET stock = stock - ? WHERE id = ? AND stock >= ?",
        (cantidad, producto_id, cantidad),
    )
    return cursor.rowcount == 1



def obtener_cabecera(conn, venta_id):
    """Datos de la venta (fecha, total) y del vendedor que la registró."""
    fila = conn.execute(
        "SELECT v.id, v.fecha, v.total, u.nombre_completo, u.nombre_usuario "
        "FROM ventas v JOIN usuarios u ON u.id = v.usuario_id "
        "WHERE v.id = ?",
        (venta_id,),
    ).fetchone()
    return dict(fila) if fila else None


def listar_detalle(conn, venta_id):
    """Líneas de una venta con los datos del producto."""
    filas = conn.execute(
        "SELECT p.codigo, p.nombre, p.medida, d.cantidad, "
        "d.precio_unitario, d.subtotal "
        "FROM detalle_venta d JOIN productos p ON p.id = d.producto_id "
        "WHERE d.venta_id = ? ORDER BY d.id",
        (venta_id,),
    )
    return [dict(fila) for fila in filas]


def listar_ventas(conn, desde=None, hasta=None, usuario_id=None):
    """Ventas con su vendedor, de la más reciente a la más antigua.

    desde / hasta: fechas 'AAAA-MM-DD' (ambas incluidas). usuario_id: solo ese vendedor.
    """
    sql = (
        "SELECT v.id, v.fecha, v.total, u.nombre_usuario, u.nombre_completo "
        "FROM ventas v JOIN usuarios u ON u.id = v.usuario_id WHERE 1 = 1"
    )
    parametros = []
    if desde:
        sql += " AND date(v.fecha) >= ?"
        parametros.append(desde)
    if hasta:
        sql += " AND date(v.fecha) <= ?"
        parametros.append(hasta)
    if usuario_id:
        sql += " AND v.usuario_id = ?"
        parametros.append(usuario_id)
    sql += " ORDER BY v.fecha DESC, v.id DESC"
    return [dict(fila) for fila in conn.execute(sql, parametros)]