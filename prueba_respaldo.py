"""Prueba de copia de seguridad y restauración.

Usa la base real, pero hace una copia antes y la restaura al terminar.
Cierra la aplicación y DB Browser antes de ejecutar:  python prueba_respaldo.py
"""
import os
import shutil
import tempfile

from app.data.conexion import obtener_conexion
from app.logic import backup_service as resp
from app.logic.permisos import PermisoDenegado

RUTA = "pernocentro.db"
shutil.copy2(RUTA, RUTA + ".respaldo")
carpeta = tempfile.mkdtemp()
previas = []


def ejecutar(sql, parametros=()):
    conn = obtener_conexion()
    with conn:
        filas = conn.execute(sql, parametros).fetchall()
    conn.close()
    return filas


def usuario(nombre):
    f = ejecutar("SELECT id, nombre_usuario, rol FROM usuarios WHERE nombre_usuario = ?", (nombre,))[0]
    return dict(f)


def stock():
    return ejecutar("SELECT stock FROM productos WHERE codigo = 'PRN-001'")[0][0]


def debe_fallar(funcion, clase, texto):
    try:
        funcion()
    except clase as error:
        assert texto in str(error), f"mensaje inesperado: {error}"
        return
    raise AssertionError(f"debía fallar: {texto}")


try:
    admin, vendedor = usuario("admin"), usuario("vendedor")

    original = stock()
    copia = resp.crear_copia(admin, carpeta)
    assert os.path.basename(copia).startswith("pernocentro_") and os.path.isfile(copia)
    assert resp.crear_copia(admin, carpeta) != copia
    h = resp.listar_historial(admin)
    assert h[0]["accion"] == "copia" and h[1]["ruta"] == copia
    print("1. Copia creada, verificada y registrada (sin sobrescribir): OK")

    ejecutar("UPDATE productos SET stock = stock + 100 WHERE codigo = 'PRN-001'")
    previas.append(resp.restaurar(admin, copia))
    assert stock() == original and os.path.isfile(previas[0])
    h = resp.listar_historial(admin)
    assert h[0]["accion"] == "restauracion" and h[0]["ruta"] == copia
    print("2. Restauración (datos recuperados, copia previa y registro): OK")

    malo = os.path.join(carpeta, "malo.db")
    with open(malo, "w") as archivo:
        archivo.write("esto no es una base de datos " * 50)
    debe_fallar(lambda: resp.restaurar(admin, malo), resp.ErrorRespaldo, "no es una base")
    vacio = os.path.join(carpeta, "vacio.db")
    open(vacio, "w").close()
    debe_fallar(lambda: resp.restaurar(admin, vacio), resp.ErrorRespaldo, "faltan tablas")
    debe_fallar(lambda: resp.restaurar(admin, RUTA), resp.ErrorRespaldo, "en uso")
    debe_fallar(lambda: resp.crear_copia(admin, ""), resp.ErrorRespaldo, "carpeta")
    assert stock() == original
    print("3. Archivos no válidos rechazados sin tocar la base: OK")

    debe_fallar(lambda: resp.crear_copia(vendedor, carpeta), PermisoDenegado, "permiso")
    debe_fallar(lambda: resp.restaurar(vendedor, copia), PermisoDenegado, "permiso")
    debe_fallar(lambda: resp.listar_historial(vendedor), PermisoDenegado, "permiso")
    print("4. El vendedor no puede usar respaldos: OK")

    print("\nTODO BIEN: la copia y la restauración funcionan.")
finally:
    shutil.copy2(RUTA + ".respaldo", RUTA)
    for ruta in previas:
        os.remove(ruta)
    shutil.rmtree(carpeta)
    print("(base restaurada)")