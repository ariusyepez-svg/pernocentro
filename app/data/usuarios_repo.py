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
