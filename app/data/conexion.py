import sqlite3
import os
import sys

def obtener_conexion():
    # Determinar la ruta de la base de datos (en la raíz junto al ejecutable)
    if getattr(sys, 'frozen', False):
        base_path = os.path.dirname(sys.executable)
    else:
        # La base de datos está en la raíz, dos niveles arriba de app/data/
        base_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

    db_path = os.path.join(base_path, "pernocentro.db")

    # Conectar a la base de datos
    conexion = sqlite3.connect(db_path)

    # Configurar la conexión
    conexion.execute("PRAGMA foreign_keys = ON;")
    conexion.row_factory = sqlite3.Row

    return conexion
