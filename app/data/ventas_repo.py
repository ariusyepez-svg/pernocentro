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