"""Prueba de la lógica del inventario.

Usa la base real, pero hace una copia antes y la restaura al terminar.
"""
import os
import shutil

from app.data.conexion import obtener_conexion
from app.logic import inventario_service as inv
from app.logic.inventario_service import ErrorInventario
from app.logic.permisos import PermisoDenegado

RUTA = "pernocentro.db"
shutil.copy2(RUTA, RUTA + ".respaldo")  # copia de seguridad antes de probar


def usuario(nombre):
    conn = obtener_conexion()
    fila = conn.execute(
        "SELECT id, rol FROM usuarios WHERE nombre_usuario = ?", (nombre,)
    ).fetchone()
    conn.close()
    return {"id": fila["id"], "rol": fila["rol"]}


def debe_fallar(funcion, clase, texto):
    try:
        funcion()
    except clase as error:
        assert texto in str(error), f"mensaje inesperado: {error}"
        return
    raise AssertionError(f"debía fallar: {texto}")


try:
    admin, vendedor = usuario("admin"), usuario("vendedor")

    # 1. Listado y stock bajo
    productos = inv.listar_productos(vendedor)
    assert len(productos) == 15
    assert sorted(p["codigo"] for p in productos if p["stock_bajo"]) == ["TOR-004", "TUE-004"]
    print("1. Listado y stock bajo: OK")

    # 2. Registrar producto (el vendedor puede)
    pid = inv.registrar_producto(vendedor, {
        "codigo": " prn-009 ", "nombre": "Perno de anclaje", "categoria": "Pernos",
        "medida": '1/2" x 4"', "stock": 12, "stock_minimo": 20,
        "precio_compra": "2,5", "precio_venta": 4,
    })
    conn = obtener_conexion()
    p = conn.execute("SELECT * FROM productos WHERE id = ?", (pid,)).fetchone()
    assert p["codigo"] == "PRN-009" and p["precio_compra"] == 2.5 and p["stock"] == 12
    m = conn.execute("SELECT * FROM movimientos_inventario WHERE producto_id = ?", (pid,)).fetchall()
    assert len(m) == 1 and m[0]["tipo"] == "entrada" and m[0]["cantidad"] == 12
    conn.close()
    print("2. Registrar producto: OK")

    # 3. Validaciones
    debe_fallar(lambda: inv.registrar_producto(vendedor, {"codigo": "PRN-009", "nombre": "x"}), ErrorInventario, "Ya existe")
    debe_fallar(lambda: inv.registrar_producto(vendedor, {"codigo": "", "nombre": "x"}), ErrorInventario, "código es obligatorio")
    debe_fallar(lambda: inv.registrar_producto(vendedor, {"codigo": "A1", "nombre": "  "}), ErrorInventario, "nombre es obligatorio")
    debe_fallar(lambda: inv.registrar_producto(vendedor, {"codigo": "A1", "nombre": "x", "stock": -1}), ErrorInventario, "no puede ser menor")
    debe_fallar(lambda: inv.registrar_producto(vendedor, {"codigo": "A1", "nombre": "x", "stock": "abc"}), ErrorInventario, "número entero")
    debe_fallar(lambda: inv.registrar_producto(vendedor, {"codigo": "A1", "nombre": "x", "precio_venta": -3}), ErrorInventario, "negativo")
    print("3. Validaciones: OK")

    # 4. Entradas de stock
    assert inv.registrar_entrada(vendedor, pid, 8, "compra al proveedor") == 20
    debe_fallar(lambda: inv.registrar_entrada(vendedor, pid, 0), ErrorInventario, "no puede ser menor")
    debe_fallar(lambda: inv.registrar_entrada(vendedor, pid, "x"), ErrorInventario, "número entero")
    debe_fallar(lambda: inv.registrar_entrada(vendedor, 99999, 1), ErrorInventario, "no existe")
    print("4. Entradas de stock: OK")

    # 5. Permisos: el vendedor NO puede editar ni eliminar
    debe_fallar(lambda: inv.editar_producto(vendedor, pid, {"codigo": "X", "nombre": "x"}), PermisoDenegado, "permiso")
    debe_fallar(lambda: inv.eliminar_producto(vendedor, pid), PermisoDenegado, "permiso")
    print("5. Permisos (el vendedor no edita ni elimina): OK")

    # 6. El administrador edita y elimina
    inv.editar_producto(admin, pid, {
        "codigo": "prn-010", "nombre": "Perno anclaje 1/2", "categoria": "Pernos",
        "medida": "", "stock_minimo": 5, "precio_compra": 3, "precio_venta": 5,
    })
    conn = obtener_conexion()
    p = conn.execute("SELECT * FROM productos WHERE id = ?", (pid,)).fetchone()
    conn.close()
    assert p["codigo"] == "PRN-010" and p["stock"] == 20 and p["medida"] is None  # el stock no cambia al editar
    debe_fallar(lambda: inv.editar_producto(admin, pid, {"codigo": "PRN-001", "nombre": "x"}), ErrorInventario, "otro producto")
    inv.eliminar_producto(admin, pid)
    assert pid not in [x["id"] for x in inv.listar_productos(admin)]
    debe_fallar(lambda: inv.eliminar_producto(admin, pid), ErrorInventario, "ya fue eliminado")
    debe_fallar(lambda: inv.registrar_entrada(vendedor, pid, 1), ErrorInventario, "eliminado")
    print("6. Editar y eliminar (administrador): OK")

finally:
    shutil.copy2(RUTA + ".respaldo", RUTA)  # deja la base como estaba
    os.remove(RUTA + ".respaldo")
    print("Base de datos restaurada.")