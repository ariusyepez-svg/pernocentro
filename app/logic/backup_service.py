"""Copia de seguridad y restauración (solo admin)."""
import os
import sqlite3
from datetime import datetime

from app.data import respaldos_repo as repo
from app.data.conexion import obtener_conexion
from app.logic.permisos import exigir_permiso


class ErrorRespaldo(Exception):
    """Error de copia o restauración, con mensaje para el usuario."""


def _ruta_base():
    conn = obtener_conexion()
    try:
        return repo.ruta_base(conn)
    finally:
        conn.close()


def _nombre_libre(carpeta, prefijo):
    """Evita sobrescribir una copia hecha en el mismo minuto."""
    ruta = os.path.join(carpeta, prefijo + ".db")
    numero = 2
    while os.path.exists(ruta):
        ruta = os.path.join(carpeta, f"{prefijo}_{numero}.db")
        numero += 1
    return ruta


def _registrar(usuario, accion, ruta):
    conn = obtener_conexion()
    try:
        with conn:
            usuario_id = repo.id_para_historial(conn, usuario["id"], usuario.get("nombre_usuario"))
            repo.insertar(conn, usuario_id, accion, ruta)
    finally:
        conn.close()


def validar_archivo(ruta):
    """Lanza ErrorRespaldo si el archivo no sirve como copia del sistema."""
    if not os.path.isfile(ruta):
        raise ErrorRespaldo("El archivo no existe.")
    try:
        integra, completa, admin = repo.revisar_archivo(ruta)
    except sqlite3.Error:
        raise ErrorRespaldo("El archivo no es una base de datos válida o está dañado.")
    if not integra:
        raise ErrorRespaldo("El archivo está dañado.")
    if not completa:
        raise ErrorRespaldo("El archivo no es una copia de este sistema (faltan tablas).")
    if not admin:
        raise ErrorRespaldo("La copia no tiene ningún administrador activo.")


def crear_copia(usuario, carpeta):
    """Crea la copia en la carpeta elegida y devuelve su ruta."""
    exigir_permiso(usuario["rol"], "respaldo")
    if not carpeta or not os.path.isdir(carpeta):
        raise ErrorRespaldo("Elige una carpeta que exista.")
    nombre = "pernocentro_" + datetime.now().strftime("%Y-%m-%d_%H-%M")
    destino = os.path.abspath(_nombre_libre(carpeta, nombre))
    try:
        repo.copiar_base(_ruta_base(), destino)
        validar_archivo(destino)
    except (sqlite3.Error, OSError):
        raise ErrorRespaldo("No se pudo crear la copia. Revisa la carpeta y el espacio libre.")
    _registrar(usuario, "copia", destino)
    return destino


def restaurar(usuario, ruta):
    """Reemplaza la base actual por la copia. Devuelve la ruta de la copia previa."""
    exigir_permiso(usuario["rol"], "respaldo")
    validar_archivo(ruta)
    actual = _ruta_base()
    if os.path.samefile(ruta, actual):
        raise ErrorRespaldo("Elegiste la base que está en uso. Elige un archivo de copia.")

    carpeta = os.path.join(os.path.dirname(actual), "respaldos")
    temporal = actual + ".restaurando"
    try:
        os.makedirs(carpeta, exist_ok=True)
        nombre = "antes_de_restaurar_" + datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        previa = _nombre_libre(carpeta, nombre)
        repo.copiar_base(actual, previa)        # copia previa de la base actual
        repo.copiar_base(ruta, temporal)
        os.replace(temporal, actual)            # reemplaza el archivo
    except (sqlite3.Error, OSError):
        raise ErrorRespaldo("No se pudo restaurar. Cierra DB Browser u otro programa "
                            "que tenga abierta la base e inténtalo otra vez.")
    finally:
        if os.path.exists(temporal):
            os.remove(temporal)
    _registrar(usuario, "restauracion", os.path.abspath(ruta))
    return previa


def listar_historial(usuario):
    exigir_permiso(usuario["rol"], "respaldo")
    conn = obtener_conexion()
    try:
        return [dict(f) for f in repo.listar(conn)]
    finally:
        conn.close()