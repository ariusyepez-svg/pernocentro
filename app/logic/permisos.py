"""Permisos por rol (tabla "Roles y permisos" de CLAUDE.md).

Se valida aquí (capa logic) y además la interfaz oculta lo que no corresponde.
"""

ADMIN = "admin"
VENDEDOR = "vendedor"

PERMISOS = {
    "registrar_venta": {ADMIN, VENDEDOR},
    "consultar_stock": {ADMIN, VENDEDOR},
    "registrar_producto": {ADMIN, VENDEDOR},
    "registrar_entrada": {ADMIN, VENDEDOR},
    "editar_eliminar_producto": {ADMIN},
    "historial_ventas": {ADMIN},
    "reportes": {ADMIN},
    "gestion_usuarios": {ADMIN},
    "respaldo": {ADMIN},
}


class PermisoDenegado(Exception):
    """Se lanza cuando un rol intenta una acción que no tiene permitida."""


def tiene_permiso(rol, accion):
    """True si el rol puede realizar la acción."""
    return rol in PERMISOS.get(accion, set())


def exigir_permiso(rol, accion):
    """Lanza PermisoDenegado si el rol no puede realizar la acción."""
    if not tiene_permiso(rol, accion):
        raise PermisoDenegado("No tienes permiso para realizar esta acción.")
