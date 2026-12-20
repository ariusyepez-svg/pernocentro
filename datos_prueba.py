import bcrypt

from app.data.conexion import obtener_conexion
from app.data.inicializar import inicializar_base

# (codigo, nombre, categoria, medida, stock, stock_minimo, precio_compra, precio_venta)
PRODUCTOS = [
    ("PRN-001", "Perno hexagonal galvanizado", "Pernos", '1/4" x 1"', 200, 50, 0.30, 0.50),
    ("PRN-002", "Perno hexagonal galvanizado", "Pernos", '3/8" x 2"', 150, 40, 0.80, 1.30),
    ("PRN-003", "Perno coche", "Pernos", '5/16" x 2"', 120, 30, 0.60, 1.00),
    ("PRN-004", "Perno de anclaje", "Pernos", '1/2" x 4"', 60, 20, 2.50, 4.00),
    ("TUE-001", "Tuerca hexagonal", "Tuercas", '1/4"', 300, 80, 0.10, 0.20),
    ("TUE-002", "Tuerca hexagonal", "Tuercas", '3/8"', 250, 60, 0.20, 0.40),
    ("TUE-003", "Tuerca de seguridad", "Tuercas", '1/2"', 80, 25, 0.60, 1.00),
    ("TUE-004", "Tuerca mariposa", "Tuercas", '5/16"', 8, 20, 0.50, 0.90),
    ("TOR-001", "Tornillo autorroscante cabeza plana", "Tornillos", '8 x 1"', 500, 100, 0.08, 0.15),
    ("TOR-002", "Tornillo para madera cabeza redonda", "Tornillos", '6 x 1 1/2"', 400, 100, 0.06, 0.12),
    ("TOR-003", "Tornillo drywall punta fina", "Tornillos", '6 x 1 1/4"', 1000, 200, 0.03, 0.06),
    ("TOR-004", "Tornillo Allen cabeza cilíndrica", "Tornillos", '1/4" x 1"', 5, 15, 0.40, 0.70),
    ("ARA-001", "Arandela plana", "Arandelas", '1/4"', 600, 150, 0.04, 0.08),
    ("ARA-002", "Arandela plana", "Arandelas", '3/8"', 500, 120, 0.06, 0.12),
    ("ARA-003", "Arandela de presión", "Arandelas", '1/2"', 300, 80, 0.10, 0.20),
]


def cargar_datos_prueba():
    """Carga productos de ejemplo y el usuario vendedor. Se puede repetir sin duplicar."""
    inicializar_base()
    conn = obtener_conexion()
    try:
        cursor = conn.cursor()

        # Productos de ejemplo (INSERT OR IGNORE evita duplicar por código)
        for producto in PRODUCTOS:
            cursor.execute(
                "INSERT OR IGNORE INTO productos "
                "(codigo, nombre, categoria, medida, stock, stock_minimo, "
                "precio_compra, precio_venta) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                producto,
            )

        # Usuario vendedor de prueba
        cursor.execute(
            "SELECT id FROM usuarios WHERE nombre_usuario = ?", ("vendedor",)
        )
        if cursor.fetchone() is None:
            hash_vendedor = bcrypt.hashpw(b"vendedor123", bcrypt.gensalt()).decode("utf-8")
            cursor.execute(
                "INSERT INTO usuarios "
                "(nombre_usuario, nombre_completo, contrasena_hash, rol, activo) "
                "VALUES (?, ?, ?, ?, ?)",
                ("vendedor", "Vendedor de prueba", hash_vendedor, "vendedor", 1),
            )

        conn.commit()
        print("Datos de prueba cargados.")
    finally:
        conn.close()


if __name__ == "__main__":
    cargar_datos_prueba()