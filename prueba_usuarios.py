"""Prueba de la gestión de usuarios (crear, activar/desactivar, rol, contraseña, último admin).

Usa la base real, pero hace una copia antes y la restaura al terminar.
Ejecutar:  python prueba_usuarios.py
"""
import shutil

from app.data.conexion import obtener_conexion
from app.logic import auth
from app.logic.auth import ErrorAutenticacion, ErrorUsuario
from app.logic.permisos import PermisoDenegado

RUTA = "pernocentro.db"
shutil.copy2(RUTA, RUTA + ".respaldo")  # copia de seguridad antes de probar


def consulta(sql, parametros=()):
    conn = obtener_conexion()
    filas = conn.execute(sql, parametros).fetchall()
    conn.close()
    return filas


def ejecutar(sql, parametros=()):
    conn = obtener_conexion()
    with conn:
        conn.execute(sql, parametros)
    conn.close()


def usuario_bd(nombre):
    return dict(consulta("SELECT * FROM usuarios WHERE nombre_usuario = ?", (nombre,))[0])


def debe_fallar(funcion, clase, texto):
    try:
        funcion()
    except clase as error:
        assert texto in str(error), f"mensaje inesperado: {error}"
        return
    raise AssertionError(f"debía fallar: {texto}")


def puede_entrar(nombre, clave):
    try:
        auth.iniciar_sesion(nombre, clave)
        return True
    except ErrorAutenticacion:
        return False


try:
    admin = {"id": usuario_bd("admin")["id"], "rol": "admin"}

    # 1. Crear usuario (con bcrypt) y validaciones
    nuevo_id = auth.crear_usuario(admin, " maria ", " María Pérez ", "clave123", "vendedor")
    fila = usuario_bd("maria")
    assert fila["id"] == nuevo_id and fila["nombre_completo"] == "María Pérez"
    assert fila["rol"] == "vendedor" and fila["activo"] == 1 and fila["fecha_creacion"]
    assert fila["contrasena_hash"].startswith("$2") and "clave123" not in fila["contrasena_hash"]
    assert puede_entrar("maria", "clave123") and not puede_entrar("maria", "otra-clave")
    debe_fallar(lambda: auth.crear_usuario(admin, "MARIA", "Otra", "clave123", "vendedor"), ErrorUsuario, "Ya existe")
    debe_fallar(lambda: auth.crear_usuario(admin, "ab", "X", "clave123", "vendedor"), ErrorUsuario, "entre 3 y 30")
    debe_fallar(lambda: auth.crear_usuario(admin, "con espacio", "X", "clave123", "vendedor"), ErrorUsuario, "sin espacios")
    debe_fallar(lambda: auth.crear_usuario(admin, "pedro", "", "clave123", "vendedor"), ErrorUsuario, "nombre completo")
    debe_fallar(lambda: auth.crear_usuario(admin, "pedro", "Pedro", "123", "vendedor"), ErrorUsuario, "al menos 6")
    debe_fallar(lambda: auth.crear_usuario(admin, "pedro", "Pedro", "a" * 73, "vendedor"), ErrorUsuario, "demasiado larga")
    debe_fallar(lambda: auth.crear_usuario(admin, "pedro", "Pedro", "clave123", "jefe"), ErrorUsuario, "rol")
    assert consulta("SELECT 1 FROM usuarios WHERE nombre_usuario = 'pedro'") == []
    print("1. Crear usuario (bcrypt, duplicados y validaciones): OK")

    # 2. Desactivar / activar
    auth.establecer_activo(admin, nuevo_id, False)
    assert usuario_bd("maria")["activo"] == 0 and not puede_entrar("maria", "clave123")
    auth.establecer_activo(admin, nuevo_id, True)
    assert usuario_bd("maria")["activo"] == 1 and puede_entrar("maria", "clave123")
    debe_fallar(lambda: auth.establecer_activo(admin, 99999, False), ErrorUsuario, "no existe")
    print("2. Desactivar y activar (el desactivado no puede entrar): OK")

    # 3. Cambiar rol
    auth.cambiar_rol(admin, nuevo_id, "admin")
    assert usuario_bd("maria")["rol"] == "admin"
    auth.cambiar_rol(admin, nuevo_id, "vendedor")
    assert usuario_bd("maria")["rol"] == "vendedor"
    debe_fallar(lambda: auth.cambiar_rol(admin, nuevo_id, "jefe"), ErrorUsuario, "rol")
    print("3. Cambiar rol: OK")

    # 4. Restablecer contraseña
    hash_antes = usuario_bd("maria")["contrasena_hash"]
    auth.restablecer_contrasena(admin, nuevo_id, "nueva456")
    assert usuario_bd("maria")["contrasena_hash"] != hash_antes
    assert puede_entrar("maria", "nueva456") and not puede_entrar("maria", "clave123")
    debe_fallar(lambda: auth.restablecer_contrasena(admin, nuevo_id, "123"), ErrorUsuario, "al menos 6")
    debe_fallar(lambda: auth.restablecer_contrasena(admin, 99999, "nueva456"), ErrorUsuario, "no existe")
    print("4. Restablecer contraseña: OK")

    # 5. Último administrador activo (se deja a 'admin' como único admin activo)
    ejecutar("UPDATE usuarios SET activo = 0 WHERE rol = 'admin' AND nombre_usuario <> 'admin'")
    debe_fallar(lambda: auth.establecer_activo(admin, admin["id"], False), ErrorUsuario, "último administrador activo")
    debe_fallar(lambda: auth.cambiar_rol(admin, admin["id"], "vendedor"), ErrorUsuario, "último administrador activo")
    assert usuario_bd("admin")["activo"] == 1 and usuario_bd("admin")["rol"] == "admin"
    # con un segundo admin sí se puede, pero nadie puede desactivarse ni cambiarse el rol a sí mismo
    segundo_id = auth.crear_usuario(admin, "jefe2", "Jefe Dos", "clave123", "admin")
    admin2 = {"id": segundo_id, "rol": "admin"}
    debe_fallar(lambda: auth.establecer_activo(admin2, segundo_id, False), ErrorUsuario, "propio usuario")
    debe_fallar(lambda: auth.cambiar_rol(admin2, segundo_id, "vendedor"), ErrorUsuario, "propio rol")
    auth.establecer_activo(admin2, admin["id"], False)          # ahora jefe2 es el último
    debe_fallar(lambda: auth.establecer_activo(admin2, segundo_id, False), ErrorUsuario, "último administrador activo")
    auth.establecer_activo(admin2, admin["id"], True)           # se reactiva a 'admin'
    auth.cambiar_rol(admin, segundo_id, "vendedor")              # con 2 admins activos se puede quitar el rol
    print("5. Último administrador activo protegido: OK")

    # 6. Permisos: el vendedor no puede gestionar usuarios
    vendedor = {"id": nuevo_id, "rol": "vendedor"}
    for llamada in (
        lambda: auth.listar_usuarios(vendedor),
        lambda: auth.crear_usuario(vendedor, "otro", "Otro", "clave123", "vendedor"),
        lambda: auth.establecer_activo(vendedor, nuevo_id, False),
        lambda: auth.cambiar_rol(vendedor, nuevo_id, "admin"),
        lambda: auth.restablecer_contrasena(vendedor, nuevo_id, "clave123"),
    ):
        debe_fallar(llamada, PermisoDenegado, "No tienes permiso")
    print("6. Permisos (el vendedor no puede gestionar usuarios): OK")

    print("\nTODO BIEN: la gestión de usuarios funciona.")
finally:
    shutil.copy2(RUTA + ".respaldo", RUTA)   # restaura la base como estaba
    print("(base restaurada)")