"""Acceso a datos de la tabla usuarios (capa data: solo SQL)."""
from app.data.conexion import obtener_conexion


def obtener_por_nombre(nombre_usuario):
    """Devuelve el usuario (dict) con ese nombre de usuario, o None si no existe."""
    conn = obtener_conexion()
    try:
        fila = conn.execute(
            "SELECT id, nombre_usuario, nombre_completo, contrasena_hash, rol, activo "
            "FROM usuarios WHERE nombre_usuario = ?",
            (nombre_usuario,),
        ).fetchone()
        return dict(fila) if fila else None
    finally:
        conn.close()


def listar(conn):
    """Todos los usuarios (sin la contraseña), ordenados por nombre de usuario."""
    filas = conn.execute(
        "SELECT id, nombre_usuario, nombre_completo, rol, activo "
        "FROM usuarios ORDER BY nombre_usuario"
    )
    return [dict(fila) for fila in filas]


def obtener(conn, usuario_id):
    """Usuario (dict, sin contraseña) por id, o None si no existe."""
    fila = conn.execute(
        "SELECT id, nombre_usuario, nombre_completo, rol, activo "
        "FROM usuarios WHERE id = ?",
        (usuario_id,),
    ).fetchone()
    return dict(fila) if fila else None


def existe_nombre(conn, nombre_usuario):
    """True si ya hay un usuario con ese nombre (sin distinguir mayúsculas)."""
    fila = conn.execute(
        "SELECT 1 FROM usuarios WHERE lower(nombre_usuario) = lower(?)",
        (nombre_usuario,),
    ).fetchone()
    return fila is not None


def insertar(conn, nombre_usuario, nombre_completo, contrasena_hash, rol):
    """Crea un usuario activo con la fecha en hora local. Devuelve el id."""
    cursor = conn.execute(
        "INSERT INTO usuarios "
        "(nombre_usuario, nombre_completo, contrasena_hash, rol, activo, fecha_creacion) "
        "VALUES (?, ?, ?, ?, 1, datetime('now', 'localtime'))",
        (nombre_usuario, nombre_completo, contrasena_hash, rol),
    )
    return cursor.lastrowid


def establecer_activo(conn, usuario_id, activo):
    conn.execute("UPDATE usuarios SET activo = ? WHERE id = ?", (1 if activo else 0, usuario_id))


def establecer_rol(conn, usuario_id, rol):
    conn.execute("UPDATE usuarios SET rol = ? WHERE id = ?", (rol, usuario_id))


def establecer_hash(conn, usuario_id, contrasena_hash):
    conn.execute("UPDATE usuarios SET contrasena_hash = ? WHERE id = ?", (contrasena_hash, usuario_id))


def contar_admins_activos(conn):
    """Cantidad de administradores con el usuario activo."""
    fila = conn.execute(
        "SELECT COUNT(*) AS n FROM usuarios WHERE rol = 'admin' AND activo = 1"
    ).fetchone()
    return fila["n"]