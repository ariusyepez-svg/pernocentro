"""Reglas de negocio del inventario (capa logic).

Cada función recibe `usuario` (dict con id y rol) y valida el permiso.
Los errores de validación se lanzan como ErrorInventario (mensaje en español).
"""
import math

from app.data import productos_repo
from app.data.conexion import obtener_conexion
from app.logic.permisos import exigir_permiso


class ErrorInventario(Exception):
    """Dato inválido o regla de negocio incumplida (el mensaje se muestra al usuario)."""


def _entero(valor, nombre, minimo=0):
    if isinstance(valor, bool):
        raise ErrorInventario(f"{nombre} debe ser un número entero.")
    try:
        if isinstance(valor, float):
            if not valor.is_integer():
                raise ValueError
            numero = int(valor)
        else:
            numero = int(str(valor).strip())
    except (ValueError, TypeError):
        raise ErrorInventario(f"{nombre} debe ser un número entero.") from None
    if numero < minimo:
        raise ErrorInventario(f"{nombre} no puede ser menor que {minimo}.")
    return numero


def _decimal(valor, nombre):
    try:
        numero = float(str(valor).strip().replace(",", ".")) if isinstance(valor, str) else float(valor)
    except (ValueError, TypeError):
        raise ErrorInventario(f"{nombre} debe ser un número.") from None
    if not math.isfinite(numero):
        raise ErrorInventario(f"{nombre} debe ser un número.")
    if numero < 0:
        raise ErrorInventario(f"{nombre} no puede ser negativo.")
    return round(numero, 2)


def _limpiar_datos(datos, con_stock):
    """Valida y normaliza los datos de un producto."""
    codigo = (datos.get("codigo") or "").strip().upper()  # mayúsculas: evita duplicados "prn-1"/"PRN-1"
    nombre = (datos.get("nombre") or "").strip()
    if not codigo:
        raise ErrorInventario("El código es obligatorio.")
    if not nombre:
        raise ErrorInventario("El nombre es obligatorio.")
    limpio = {
        "codigo": codigo,
        "nombre": nombre,
        "categoria": (datos.get("categoria") or "").strip() or None,
        "medida": (datos.get("medida") or "").strip() or None,
        "stock_minimo": _entero(datos.get("stock_minimo", 0), "El stock mínimo"),
        "precio_compra": _decimal(datos.get("precio_compra", 0), "El precio de compra"),
        "precio_venta": _decimal(datos.get("precio_venta", 0), "El precio de venta"),
    }
    if con_stock:
        limpio["stock"] = _entero(datos.get("stock", 0), "El stock inicial")
    return limpio


def es_stock_bajo(producto):
    """Stock en el mínimo o por debajo."""
    return producto["stock"] <= producto["stock_minimo"]


def listar_productos(usuario, filtro=""):
    """Productos activos (con marca 'stock_bajo'), filtrados por código o nombre."""
    exigir_permiso(usuario["rol"], "consultar_stock")
    conn = obtener_conexion()
    try:
        productos = productos_repo.listar(conn, filtro)
    finally:
        conn.close()
    for producto in productos:
        producto["stock_bajo"] = es_stock_bajo(producto)
    return productos


def listar_categorias(usuario):
    exigir_permiso(usuario["rol"], "consultar_stock")
    conn = obtener_conexion()
    try:
        return productos_repo.listar_categorias(conn)
    finally:
        conn.close()


def registrar_producto(usuario, datos):
    """Crea un producto. Si trae stock inicial, registra el movimiento de entrada."""
    exigir_permiso(usuario["rol"], "registrar_producto")
    datos = _limpiar_datos(datos, con_stock=True)
    conn = obtener_conexion()
    try:
        with conn:  # una sola transacción
            if productos_repo.obtener_por_codigo(conn, datos["codigo"]):
                raise ErrorInventario(
                    f"Ya existe un producto con el código {datos['codigo']} "
                    "(puede estar dado de baja)."
                )
            producto_id = productos_repo.insertar(conn, datos)
            if datos["stock"] > 0:
                productos_repo.insertar_movimiento(
                    conn, producto_id, "entrada", datos["stock"], usuario["id"], "stock inicial"
                )
        return producto_id
    finally:
        conn.close()


def registrar_entrada(usuario, producto_id, cantidad, referencia=""):
    """Suma stock a un producto y guarda el movimiento 'entrada'. Devuelve el nuevo stock."""
    exigir_permiso(usuario["rol"], "registrar_entrada")
    cantidad = _entero(cantidad, "La cantidad", minimo=1)
    conn = obtener_conexion()
    try:
        with conn:
            producto = productos_repo.obtener(conn, producto_id)
            if producto is None or not producto["activo"]:
                raise ErrorInventario("El producto no existe o fue eliminado.")
            productos_repo.sumar_stock(conn, producto_id, cantidad)
            productos_repo.insertar_movimiento(
                conn, producto_id, "entrada", cantidad, usuario["id"],
                (referencia or "").strip() or "entrada de stock",
            )
        return producto["stock"] + cantidad
    finally:
        conn.close()


def editar_producto(usuario, producto_id, datos):
    """Edita los datos de un producto (solo admin). No cambia el stock."""
    exigir_permiso(usuario["rol"], "editar_eliminar_producto")
    datos = _limpiar_datos(datos, con_stock=False)
    conn = obtener_conexion()
    try:
        with conn:
            producto = productos_repo.obtener(conn, producto_id)
            if producto is None or not producto["activo"]:
                raise ErrorInventario("El producto no existe o fue eliminado.")
            repetido = productos_repo.obtener_por_codigo(conn, datos["codigo"])
            if repetido and repetido["id"] != producto_id:
                raise ErrorInventario(
                    f"Ya existe otro producto con el código {datos['codigo']} "
                    "(puede estar dado de baja)."
                )
            productos_repo.actualizar(conn, producto_id, datos)
    finally:
        conn.close()


def eliminar_producto(usuario, producto_id):
    """Baja lógica de un producto (solo admin)."""
    exigir_permiso(usuario["rol"], "editar_eliminar_producto")
    conn = obtener_conexion()
    try:
        with conn:
            producto = productos_repo.obtener(conn, producto_id)
            if producto is None or not producto["activo"]:
                raise ErrorInventario("El producto no existe o ya fue eliminado.")
            productos_repo.dar_de_baja(conn, producto_id)
    finally:
        conn.close()


def stock_critico(usuario):
    """Productos con stock en el mínimo o por debajo (solo admin), los más urgentes primero."""
    exigir_permiso(usuario["rol"], "reportes")
    conn = obtener_conexion()
    try:
        productos = productos_repo.listar(conn)
    finally:
        conn.close()
    criticos = [p for p in productos if es_stock_bajo(p)]
    for p in criticos:
        p["estado"] = "Agotado" if p["stock"] <= 0 else "Bajo"
    criticos.sort(key=lambda p: (p["stock"] - p["stock_minimo"], p["codigo"]))
    return criticos


def listar_entradas(usuario, desde, hasta, filtro=""):
    """Historial de entradas de stock entre dos fechas 'AAAA-MM-DD'.

    Devuelve {'filas': [...], 'total_entradas': n, 'total_unidades': n}.
    """
    exigir_permiso(usuario["rol"], "consultar_stock")
    if not desde or not hasta:
        raise ErrorInventario("Indica las fechas «Desde» y «Hasta».")
    if desde > hasta:
        raise ErrorInventario("La fecha «Desde» no puede ser posterior a «Hasta».")
    conn = obtener_conexion()
    try:
        filas = productos_repo.listar_entradas(conn, desde, hasta, filtro)
    finally:
        conn.close()
    return {
        "filas": filas,
        "total_entradas": len(filas),
        "total_unidades": sum(f["cantidad"] for f in filas),
    }