"""Autenticación de usuarios (capa logic)."""
import bcrypt

from app.data import usuarios_repo


class ErrorAutenticacion(Exception):
    """Credenciales inválidas o usuario inactivo (el mensaje se muestra al usuario)."""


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
