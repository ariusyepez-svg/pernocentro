"""Reglas de negocio de las ventas (capa logic).

registrar_venta guarda la venta, su detalle, descuenta el stock y registra los
movimientos de salida en UNA sola transacción: si algo falla, no se guarda nada.
"""
from decimal import ROUND_HALF_UP, Decimal

from app.data import productos_repo, reportes_repo, usuarios_repo, ventas_repo
from app.data.conexion import obtener_conexion
from app.logic.permisos import exigir_permiso

CENTAVOS = Decimal("0.01")


class ErrorVenta(Exception):
    """Venta inválida (el mensaje se muestra al usuario)."""


def calcular_subtotal(precio_unitario, cantidad):
    """Precio x cantidad con 2 decimales (Decimal evita errores de coma flotante)."""
    subtotal = Decimal(str(precio_unitario or 0)) * int(cantidad)
    return float(subtotal.quantize(CENTAVOS, rounding=ROUND_HALF_UP))


def calcular_total(subtotales):
    """Suma de subtotales con 2 decimales."""
    total = sum((Decimal(str(s)) for s in subtotales), Decimal("0"))
    return float(total.quantize(CENTAVOS, rounding=ROUND_HALF_UP))


def _cantidad_valida(valor):
    if isinstance(valor, bool):
        raise ErrorVenta("La cantidad debe ser un número entero.")
    try:
        if isinstance(valor, float):
            if not valor.is_integer():
                raise ValueError
            numero = int(valor)
        else:
            numero = int(str(valor).strip())
    except (ValueError, TypeError):
        raise ErrorVenta("La cantidad debe ser un número entero.") from None
    if numero <= 0:
        raise ErrorVenta("La cantidad debe ser mayor que cero.")
    return numero


def _agrupar_items(items):
    """Valida las cantidades y suma las de un mismo producto repetido."""
    if not items:
        raise ErrorVenta("La venta no tiene productos.")
    cantidades = {}
    for item in items:
        cantidad = _cantidad_valida(item.get("cantidad"))
        producto_id = item.get("producto_id")
        cantidades[producto_id] = cantidades.get(producto_id, 0) + cantidad
    return cantidades


def registrar_venta(usuario, items):
    """Registra una venta. items = [{"producto_id": 1, "cantidad": 3}, ...].

    Devuelve {"venta_id": ..., "total": ...}. El precio se toma de la base de datos.
    """
    exigir_permiso(usuario["rol"], "registrar_venta")
    cantidades = _agrupar_items(items)

    conn = obtener_conexion()
    try:
        with conn:  # una sola transacción: si algo falla, se deshace todo
            lineas = []
            for producto_id, cantidad in cantidades.items():
                producto = productos_repo.obtener(conn, producto_id)
                if producto is None or not producto["activo"]:
                    raise ErrorVenta("Un producto de la venta no existe o fue eliminado.")
                if producto["stock"] < cantidad:
                    raise ErrorVenta(
                        f"Stock insuficiente de {producto['codigo']} - {producto['nombre']}: "
                        f"disponible {producto['stock']}, solicitado {cantidad}."
                    )
                precio = producto["precio_venta"] or 0
                lineas.append({
                    "producto_id": producto_id,
                    "codigo": producto["codigo"],
                    "cantidad": cantidad,
                    "precio": precio,
                    "subtotal": calcular_subtotal(precio, cantidad),
                })

            total = calcular_total(linea["subtotal"] for linea in lineas)
            venta_id = ventas_repo.insertar_venta(conn, usuario["id"], total)
            for linea in lineas:
                ventas_repo.insertar_detalle(
                    conn, venta_id, linea["producto_id"], linea["cantidad"],
                    linea["precio"], linea["subtotal"],
                )
                if not ventas_repo.descontar_stock(conn, linea["producto_id"], linea["cantidad"]):
                    raise ErrorVenta(f"Stock insuficiente de {linea['codigo']}.")
                productos_repo.insertar_movimiento(
                    conn, linea["producto_id"], "salida", linea["cantidad"],
                    usuario["id"], f"venta {venta_id}",
                )
        return {"venta_id": venta_id, "total": total}
    finally:
        conn.close()

def obtener_boleta(usuario, venta_id):
    """Datos para imprimir la boleta de una venta: fecha, vendedor, total e items."""
    exigir_permiso(usuario["rol"], "registrar_venta")
    conn = obtener_conexion()
    try:
        boleta = ventas_repo.obtener_cabecera(conn, venta_id)
        if boleta is None:
            raise ErrorVenta("La venta no existe.")
        boleta["items"] = ventas_repo.listar_detalle(conn, venta_id)
        return boleta
    finally:
        conn.close()


def listar_ventas(usuario, desde=None, hasta=None, usuario_id=None):
    """Historial de ventas (solo admin). Fechas 'AAAA-MM-DD'; usuario_id filtra por vendedor."""
    exigir_permiso(usuario["rol"], "historial_ventas")
    if desde and hasta and desde > hasta:
        raise ErrorVenta("La fecha «Desde» no puede ser posterior a «Hasta».")
    conn = obtener_conexion()
    try:
        return ventas_repo.listar_ventas(conn, desde, hasta, usuario_id)
    finally:
        conn.close()


def listar_vendedores(usuario):
    """Usuarios del sistema, para el filtro del historial (solo admin)."""
    exigir_permiso(usuario["rol"], "historial_ventas")
    conn = obtener_conexion()
    try:
        return usuarios_repo.listar(conn)
    finally:
        conn.close()


# ---------- reportes (solo admin) ----------
FORMATOS_PERIODO = {"dia": "%Y-%m-%d", "mes": "%Y-%m"}


def _preparar_reporte(usuario, desde, hasta, agrupar=None):
    """Valida permiso, fechas y agrupación. Devuelve el formato de periodo."""
    exigir_permiso(usuario["rol"], "reportes")
    if not desde or not hasta:
        raise ErrorVenta("Indica las fechas «Desde» y «Hasta».")
    if desde > hasta:
        raise ErrorVenta("La fecha «Desde» no puede ser posterior a «Hasta».")
    if agrupar is None:
        return None
    if agrupar not in FORMATOS_PERIODO:
        raise ErrorVenta("La agrupación debe ser por día o por mes.")
    return FORMATOS_PERIODO[agrupar]


def reporte_ventas_por_periodo(usuario, desde, hasta, agrupar="dia"):
    """{'filas': [{periodo, cantidad_ventas, total}], 'total_ventas', 'total_importe'}."""
    formato = _preparar_reporte(usuario, desde, hasta, agrupar)
    conn = obtener_conexion()
    try:
        filas = reportes_repo.ventas_por_periodo(conn, desde, hasta, formato)
    finally:
        conn.close()
    return {
        "filas": filas,
        "total_ventas": sum(f["cantidad_ventas"] for f in filas),
        "total_importe": calcular_total(f["total"] for f in filas),
    }


def reporte_productos_mas_vendidos(usuario, desde, hasta, categoria=None):
    """{'filas': [{codigo, nombre, categoria, unidades, importe}], 'total_unidades', 'total_importe'}."""
    _preparar_reporte(usuario, desde, hasta)
    conn = obtener_conexion()
    try:
        filas = reportes_repo.productos_mas_vendidos(conn, desde, hasta, categoria)
    finally:
        conn.close()
    return {
        "filas": filas,
        "total_unidades": sum(f["unidades"] for f in filas),
        "total_importe": calcular_total(f["importe"] for f in filas),
    }


def reporte_ganancias_por_periodo(usuario, desde, hasta, agrupar="dia"):
    """{'filas': [{periodo, ingresos, costo, ganancia}], 'ingresos', 'costo', 'ganancia'}."""
    formato = _preparar_reporte(usuario, desde, hasta, agrupar)
    conn = obtener_conexion()
    try:
        filas = reportes_repo.ganancias_por_periodo(conn, desde, hasta, formato)
    finally:
        conn.close()
    return {
        "filas": filas,
        "ingresos": calcular_total(f["ingresos"] for f in filas),
        "costo": calcular_total(f["costo"] for f in filas),
        "ganancia": calcular_total(f["ganancia"] for f in filas),
    }