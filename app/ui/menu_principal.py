"""Menú principal: muestra solo las opciones permitidas para el rol del usuario.

Cada pantalla es una clase en su propio archivo de app/ui. Si el archivo aún no
existe, se muestra un marcador. Convención para las pantallas de los módulos
siguientes: la clase recibe el usuario (dict con id, nombre_usuario,
nombre_completo y rol) en su constructor: MiPantalla(usuario).
"""
import importlib

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QListWidget, QMainWindow, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)

from app.logic.permisos import tiene_permiso
from app.ui.estilo import RUTA_LOGO

# (texto del menú, permiso requerido, módulo de la pantalla, clase de la pantalla)
OPCIONES = [
    ("Inventario", "consultar_stock", "app.ui.inventario", "InventarioWidget"),
    ("Ventas", "registrar_venta", "app.ui.ventas", "VentasWidget"),
    ("Historial de ventas", "historial_ventas", "app.ui.historial_ventas", "HistorialVentasWidget"),
    ("Reportes", "reportes", "app.ui.reportes", "ReportesWidget"),
    ("Usuarios", "gestion_usuarios", "app.ui.usuarios", "UsuariosWidget"),
    ("Respaldo", "respaldo", "app.ui.respaldo", "RespaldoWidget"),
]


def _marcador(texto):
    etiqueta = QLabel(f"«{texto}» aún no está disponible.\nSe construye en un módulo siguiente.")
    etiqueta.setAlignment(Qt.AlignCenter)
    return etiqueta


class MenuPrincipal(QMainWindow):
    """Ventana principal. Emite cerrar_sesion cuando el usuario sale."""

    cerrar_sesion = Signal()

    def __init__(self, usuario):
        super().__init__()
        self.usuario = usuario
        self.setWindowTitle("Pernocentro Emanuel")
        self.resize(1100, 720)

        # Solo las opciones que el rol puede usar
        self._opciones = [o for o in OPCIONES if tiene_permiso(usuario["rol"], o[1])]
        self._pantallas = {}  # índice del menú -> widget ya creado

        nombre = usuario.get("nombre_completo") or usuario["nombre_usuario"]
        lbl_usuario = QLabel(f"Usuario: {nombre}\nRol: {usuario['rol']}")
        lbl_usuario.setObjectName("usuario")

        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        logo.setPixmap(QPixmap(RUTA_LOGO).scaled(
            190, 190, Qt.KeepAspectRatio, Qt.SmoothTransformation))

        self.lista = QListWidget()
        for texto, _permiso, _modulo, _clase in self._opciones:
            self.lista.addItem(texto)

        btn_salir = QPushButton("Cerrar sesión")
        btn_salir.clicked.connect(self.cerrar_sesion.emit)

        barra = QVBoxLayout()
        barra.addWidget(logo)
        barra.addWidget(lbl_usuario)
        barra.addWidget(self.lista)
        barra.addWidget(btn_salir)
        contenedor_barra = QWidget()
        contenedor_barra.setObjectName("barra")
        contenedor_barra.setAttribute(Qt.WA_StyledBackground, True)
        contenedor_barra.setLayout(barra)
        contenedor_barra.setFixedWidth(220)

        self.pila = QStackedWidget()
        self.pila.addWidget(_marcador("Bienvenido"))

        central = QWidget()
        disposicion = QHBoxLayout(central)
        disposicion.setContentsMargins(0, 0, 8, 0)
        disposicion.addWidget(contenedor_barra)
        disposicion.addWidget(self.pila, 1)
        self.setCentralWidget(central)

        self.lista.currentRowChanged.connect(self._mostrar)
        if self._opciones:
            self.lista.setCurrentRow(0)

    def _crear_pantalla(self, indice):
        texto, _permiso, modulo, clase = self._opciones[indice]
        try:
            clase_pantalla = getattr(importlib.import_module(modulo), clase)
        except ModuleNotFoundError as error:
            if error.name != modulo:  # falta otra librería: no lo ocultes
                raise
            return _marcador(texto)
        return clase_pantalla(self.usuario)

    def _mostrar(self, indice):
        if indice < 0:
            return
        if indice not in self._pantallas:
            pantalla = self._crear_pantalla(indice)
            self._pantallas[indice] = pantalla
            self.pila.addWidget(pantalla)
        self.pila.setCurrentWidget(self._pantallas[indice])
