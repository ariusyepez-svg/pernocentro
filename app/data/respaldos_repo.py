"""SQL de las copias de seguridad y de la tabla historial_respaldos."""
import pathlib
import sqlite3

TABLAS = {"usuarios", "productos", "ventas", "detalle_venta",
          "movimientos_inventario", "historial_respaldos"}


def ruta_base(conn):
    """Ruta del archivo de la base que está usando la conexión."""
    return conn.execute("PRAGMA database_list").fetchone()[2]


def copiar_base(origen, destino):
    """Copia un archivo SQLite en otro con la API backup de sqlite3."""
    conn_origen = sqlite3.connect(origen)
    conn_destino = sqlite3.connect(destino)
    try:
        conn_origen.backup(conn_destino)
    finally:
        conn_destino.close()
        conn_origen.close()


def revisar_archivo(ruta):
    """Abre el archivo en solo lectura. Devuelve (integridad_ok, tiene_6_tablas, tiene_admin)."""
    conn = sqlite3.connect(pathlib.Path(ruta).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        integra = conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        tablas = {f[0] for f in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        completa = TABLAS <= tablas
        admin = completa and conn.execute(
            "SELECT 1 FROM usuarios WHERE rol = 'admin' AND activo = 1").fetchone() is not None
        return integra, completa, admin
    finally:
        conn.close()


def id_para_historial(conn, usuario_id, nombre_usuario):
    """Id del usuario en esta base; si no existe (copia antigua), un admin activo."""
    fila = conn.execute(
        "SELECT id FROM usuarios WHERE nombre_usuario = ? OR (? IS NULL AND id = ?)",
        (nombre_usuario, nombre_usuario, usuario_id)).fetchone()
    if fila is None:
        fila = conn.execute(
            "SELECT id FROM usuarios WHERE rol = 'admin' AND activo = 1 ORDER BY id").fetchone()
    return fila[0]


def insertar(conn, usuario_id, accion, ruta):
    conn.execute(
        "INSERT INTO historial_respaldos (fecha, usuario_id, accion, ruta) "
        "VALUES (datetime('now','localtime'), ?, ?, ?)", (usuario_id, accion, ruta))


def listar(conn):
    return conn.execute(
        "SELECT h.id, h.fecha, u.nombre_usuario, h.accion, h.ruta "
        "FROM historial_respaldos h JOIN usuarios u ON u.id = h.usuario_id "
        "ORDER BY h.id DESC").fetchall()