"""Acceso a datos de productos y movimientos de inventario (capa data: solo SQL).

Todas las funciones reciben la conexión `conn`; la transacción la controla la
capa logic (with conn: ...).
"""

COLUMNAS = (
    "id, codigo, nombre, categoria, medida, stock, stock_minimo, "
    "precio_compra, precio_venta, activo"
)


def listar(conn, filtro=""):
    """Productos activos; si hay filtro, busca en código o nombre."""
    sql = f"SELECT {COLUMNAS} FROM productos WHERE activo = 1"
    parametros = []
    filtro = (filtro or "").strip()
    if filtro:
        patron = "%" + filtro.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        sql += " AND (codigo LIKE ? ESCAPE '\\' OR nombre LIKE ? ESCAPE '\\')"
        parametros = [patron, patron]
    sql += " ORDER BY codigo"
    return [dict(fila) for fila in conn.execute(sql, parametros)]


def listar_categorias(conn):
    filas = conn.execute(
        "SELECT DISTINCT categoria FROM productos "
        "WHERE activo = 1 AND categoria IS NOT NULL AND categoria <> '' "
        "ORDER BY categoria"
    )
    return [fila["categoria"] for fila in filas]


def obtener(conn, producto_id):
    fila = conn.execute(
        f"SELECT {COLUMNAS} FROM productos WHERE id = ?", (producto_id,)
    ).fetchone()
    return dict(fila) if fila else None


def obtener_por_codigo(conn, codigo):
    fila = conn.execute(
        f"SELECT {COLUMNAS} FROM productos WHERE codigo = ?", (codigo,)
    ).fetchone()
    return dict(fila) if fila else None


def insertar(conn, datos):
    cursor = conn.execute(
        "INSERT INTO productos (codigo, nombre, categoria, medida, stock, "
        "stock_minimo, precio_compra, precio_venta) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (
            datos["codigo"], datos["nombre"], datos["categoria"], datos["medida"],
            datos["stock"], datos["stock_minimo"],
            datos["precio_compra"], datos["precio_venta"],
        ),
    )
    return cursor.lastrowid


def actualizar(conn, producto_id, datos):
    """Actualiza los datos del producto. El stock NO se modifica aquí."""
    conn.execute(
        "UPDATE productos SET codigo = ?, nombre = ?, categoria = ?, medida = ?, "
        "stock_minimo = ?, precio_compra = ?, precio_venta = ? WHERE id = ?",
        (
            datos["codigo"], datos["nombre"], datos["categoria"], datos["medida"],
            datos["stock_minimo"], datos["precio_compra"], datos["precio_venta"],
            producto_id,
        ),
    )


def dar_de_baja(conn, producto_id):
    """Baja lógica: el producto deja de listarse pero se conserva su historial."""
    conn.execute("UPDATE productos SET activo = 0 WHERE id = ?", (producto_id,))


def sumar_stock(conn, producto_id, cantidad):
    conn.execute(
        "UPDATE productos SET stock = stock + ? WHERE id = ?", (cantidad, producto_id)
    )


def insertar_movimiento(conn, producto_id, tipo, cantidad, usuario_id, referencia=None):
    """Registra un movimiento ('entrada' o 'salida') con fecha en hora local."""
    conn.execute(
        "INSERT INTO movimientos_inventario "
        "(producto_id, tipo, cantidad, fecha, usuario_id, referencia) "
        "VALUES (?, ?, ?, datetime('now', 'localtime'), ?, ?)",
        (producto_id, tipo, cantidad, usuario_id, referencia),
    )

def listar_entradas(conn, desde, hasta, filtro=""):
    """Entradas de stock (incluye el stock inicial), de la más reciente a la más antigua.

    desde / hasta: fechas 'AAAA-MM-DD' (ambas incluidas).
    filtro: texto que se busca en el código o el nombre del producto.
    """
    sql = (
        "SELECT m.id, m.fecha, p.codigo, p.nombre, m.cantidad, m.referencia, "
        "u.nombre_usuario, u.nombre_completo "
        "FROM movimientos_inventario m "
        "JOIN productos p ON p.id = m.producto_id "
        "JOIN usuarios u ON u.id = m.usuario_id "
        "WHERE m.tipo = 'entrada' AND date(m.fecha) >= ? AND date(m.fecha) <= ?"
    )
    parametros = [desde, hasta]
    filtro = (filtro or "").strip()
    if filtro:
        patron = "%" + filtro.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        sql += " AND (p.codigo LIKE ? ESCAPE '\\' OR p.nombre LIKE ? ESCAPE '\\')"
        parametros += [patron, patron]
    sql += " ORDER BY m.fecha DESC, m.id DESC"
    return [dict(fila) for fila in conn.execute(sql, parametros)]