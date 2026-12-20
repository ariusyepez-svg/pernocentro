import os

import bcrypt

from app.data.conexion import obtener_conexion

RUTA_ESQUEMA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "esquema.sql")


def inicializar_base():
    """Crea las tablas si la base está vacía y el usuario admin si no existe."""
    conn = obtener_conexion()
    try:
        cursor = conn.cursor()

        # Si no hay tablas, ejecuta el esquema
        cursor.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        )
        if not cursor.fetchall():
            with open(RUTA_ESQUEMA, "r", encoding="utf-8") as archivo:
                cursor.executescript(archivo.read())

        # Crea el administrador inicial solo si no existe
        cursor.execute(
            "SELECT id FROM usuarios WHERE nombre_usuario = ?", ("admin",)
        )
        if cursor.fetchone() is None:
            hash_admin = bcrypt.hashpw(b"admin123", bcrypt.gensalt()).decode("utf-8")
            cursor.execute(
                "INSERT INTO usuarios "
                "(nombre_usuario, nombre_completo, contrasena_hash, rol, activo) "
                "VALUES (?, ?, ?, ?, ?)",
                ("admin", "Administrador", hash_admin, "admin", 1),
            )

        conn.commit()
    finally:
        conn.close()