"""Autenticación de usuarios (capa logic)."""
import sqlite3

import bcrypt

from app.data import usuarios_repo
from app.data.conexion import obtener_conexion
from app.logic.permisos import exigir_permiso


class ErrorAutenticacion(Exception):
    """Credenciales inválidas o usuario inactivo (el mensaje se muestra al usuario)."""


class ErrorUsuario(Exception):
    """Dato inválido o regla incumplida al gestionar usuarios (el mensaje se muestra al usuario)."""


# Usuario que inició sesión (dict sin el hash). None si no hay sesión.
_usuario_actual = None


def _contrasena_valida(contrasena, hash_guardado):
    try:
        return bcrypt.checkpw(contrasena.encode("utf-8"), hash_guardado.encode("utf-8"))
    except ValueError:
        # hash dañado o contraseña demasiado larga para bcrypt
        return False


def iniciar_sesion(nombre_usuario, contrasena):
    """Verifica las credenciales con bcrypt y devuelve el usuario con su rol."""
    global _usuario_actual
    nombre_usuario = (nombre_usuario or "").strip()
    if not nombre_usuario or not contrasena:
        raise ErrorAutenticacion("Ingresa tu usuario y tu contraseña.")

    usuario = usuarios_repo.obtener_por_nombre(nombre_usuario)
    # Mensaje genérico: no revela si el usuario existe o no.
    if usuario is None or not _contrasena_valida(contrasena, usuario["contrasena_hash"]):
        raise ErrorAutenticacion("Usuario o contraseña incorrectos.")
    if not usuario["activo"]:
        raise ErrorAutenticacion("Tu usuario está desactivado. Consulta con el administrador.")

    _usuario_actual = {
        "id": usuario["id"],
        "nombre_usuario": usuario["nombre_usuario"],
        "nombre_completo": usuario["nombre_completo"],
        "rol": usuario["rol"],
    }
    return dict(_usuario_actual)


def obtener_usuario_actual():
    """Usuario con sesión iniciada (dict) o None."""
    return dict(_usuario_actual) if _usuario_actual else None


def cerrar_sesion():
    global _usuario_actual
    _usuario_actual = None


# ---------- gestión de usuarios (solo admin) ----------
ROLES = ("admin", "vendedor")
MIN_CONTRASENA = 6


def _validar_contrasena(contrasena):
    if not contrasena or len(contrasena) < MIN_CONTRASENA:
        raise ErrorUsuario(f"La contraseña debe tener al menos {MIN_CONTRASENA} caracteres.")
    if len(contrasena.encode("utf-8")) > 72:  # límite de bcrypt
        raise ErrorUsuario("La contraseña es demasiado larga (máximo 72 caracteres).")


def _crear_hash(contrasena):
    return bcrypt.hashpw(contrasena.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _obtener_objetivo(conn, usuario_id):
    objetivo = usuarios_repo.obtener(conn, usuario_id)
    if objetivo is None:
        raise ErrorUsuario("El usuario no existe.")
    return objetivo


def _es_ultimo_admin(conn, objetivo):
    """True si el usuario es el único administrador activo."""
    return (
        objetivo["rol"] == "admin"
        and objetivo["activo"]
        and usuarios_repo.contar_admins_activos(conn) <= 1
    )


def listar_usuarios(usuario):
    exigir_permiso(usuario["rol"], "gestion_usuarios")
    conn = obtener_conexion()
    try:
        return usuarios_repo.listar(conn)
    finally:
        conn.close()


def crear_usuario(usuario, nombre_usuario, nombre_completo, contrasena, rol):
    """Crea un usuario activo con la contraseña guardada con bcrypt. Devuelve su id."""
    exigir_permiso(usuario["rol"], "gestion_usuarios")
    nombre_usuario = (nombre_usuario or "").strip()
    nombre_completo = (nombre_completo or "").strip()
    if not 3 <= len(nombre_usuario) <= 30 or " " in nombre_usuario:
        raise ErrorUsuario("El usuario debe tener entre 3 y 30 caracteres, sin espacios.")
    if not nombre_completo:
        raise ErrorUsuario("El nombre completo es obligatorio.")
    if rol not in ROLES:
        raise ErrorUsuario("El rol debe ser administrador o vendedor.")
    _validar_contrasena(contrasena)
    hash_nuevo = _crear_hash(contrasena)

    conn = obtener_conexion()
    try:
        with conn:
            if usuarios_repo.existe_nombre(conn, nombre_usuario):
                raise ErrorUsuario("Ya existe un usuario con ese nombre.")
            return usuarios_repo.insertar(conn, nombre_usuario, nombre_completo, hash_nuevo, rol)
    except sqlite3.IntegrityError:
        raise ErrorUsuario("Ya existe un usuario con ese nombre.") from None
    finally:
        conn.close()


def establecer_activo(usuario, usuario_id, activo):
    """Activa o desactiva un usuario. No se puede desactivar al último admin activo."""
    exigir_permiso(usuario["rol"], "gestion_usuarios")
    conn = obtener_conexion()
    try:
        with conn:
            objetivo = _obtener_objetivo(conn, usuario_id)
            if bool(objetivo["activo"]) == bool(activo):
                return  # ya estaba así
            if not activo:
                if _es_ultimo_admin(conn, objetivo):
                    raise ErrorUsuario("No se puede desactivar al último administrador activo.")
                if objetivo["id"] == usuario["id"]:
                    raise ErrorUsuario("No puedes desactivar tu propio usuario.")
            usuarios_repo.establecer_activo(conn, usuario_id, activo)
    finally:
        conn.close()


def cambiar_rol(usuario, usuario_id, rol):
    """Cambia el rol de un usuario. No se puede quitar el rol al último admin activo."""
    exigir_permiso(usuario["rol"], "gestion_usuarios")
    if rol not in ROLES:
        raise ErrorUsuario("El rol debe ser administrador o vendedor.")
    conn = obtener_conexion()
    try:
        with conn:
            objetivo = _obtener_objetivo(conn, usuario_id)
            if objetivo["rol"] == rol:
                return  # ya tenía ese rol
            if objetivo["rol"] == "admin":
                if _es_ultimo_admin(conn, objetivo):
                    raise ErrorUsuario(
                        "No se puede quitar el rol de administrador al último administrador activo."
                    )
                if objetivo["id"] == usuario["id"]:
                    raise ErrorUsuario("No puedes cambiar tu propio rol.")
            usuarios_repo.establecer_rol(conn, usuario_id, rol)
    finally:
        conn.close()


def restablecer_contrasena(usuario, usuario_id, contrasena_nueva):
    """Pone una contraseña nueva a un usuario (se guarda con bcrypt)."""
    exigir_permiso(usuario["rol"], "gestion_usuarios")
    _validar_contrasena(contrasena_nueva)
    hash_nuevo = _crear_hash(contrasena_nueva)
    conn = obtener_conexion()
    try:
        with conn:
            _obtener_objetivo(conn, usuario_id)
            usuarios_repo.establecer_hash(conn, usuario_id, hash_nuevo)
    finally:
        conn.close()