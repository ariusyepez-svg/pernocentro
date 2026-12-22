"""Colores y estilo visual de toda la aplicación (tomados del logo)."""
import os

from PySide6.QtGui import QColor, QPalette

_CARPETA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "recursos")
RUTA_LOGO = os.path.join(_CARPETA, "logo.png")
RUTA_ICONO = os.path.join(_CARPETA, "icono.ico")

NEGRO = "#1d1d1d"      # fondo del logo
DORADO = "#f2b91d"
ROJO = "#c62828"

HOJA = f"""
QWidget {{ font-family: "Segoe UI"; font-size: 10.5pt; }}
QMainWindow, QDialog {{ background: #f4f2ee; }}

#barra, #login {{ background: {NEGRO}; }}
#barra QLabel, #login QLabel {{ color: #f5f5f5; }}
#barra #usuario {{ color: {DORADO}; font-weight: bold; padding: 6px; }}
#login #error {{ color: #ff8a80; }}
#barra QListWidget {{ background: {NEGRO}; color: #eeeeee; border: none; outline: 0; }}
#barra QListWidget::item {{ padding: 11px 12px; border-radius: 6px; margin: 2px 0; }}
#barra QListWidget::item:hover {{ background: #353535; }}
#barra QListWidget::item:selected {{ background: {DORADO}; color: {NEGRO}; font-weight: bold; }}
#barra QPushButton {{ background: {ROJO}; border-color: {ROJO}; }}
#barra QPushButton:hover {{ background: #e53935; color: white; }}

QPushButton {{ background: #2e2e2e; color: white; border: 1px solid #2e2e2e;
               border-radius: 6px; padding: 7px 16px; font-weight: bold; }}
QPushButton:hover {{ background: #454545; color: {DORADO}; }}
QPushButton:default, #login QPushButton {{ background: {DORADO}; border-color: {DORADO};
               color: {NEGRO}; }}
QPushButton:default:hover, #login QPushButton:hover {{ background: #ffd04d; color: {NEGRO}; }}
QPushButton:disabled {{ background: #cfccc5; border-color: #cfccc5; color: #7a776f; }}

QLineEdit {{
    background: white; color: {NEGRO}; border: 1px solid #c9c5bc;
    border-radius: 6px; padding: 5px 8px; }}
QLineEdit:focus {{
    border: 2px solid {DORADO}; }}

QTableWidget {{ background: white; alternate-background-color: #faf7ef;
    border: 1px solid #d8d4ca; border-radius: 6px; gridline-color: #e6e2d8;
    selection-background-color: #ffe08a; selection-color: {NEGRO}; }}
QHeaderView::section {{ background: {NEGRO}; color: {DORADO}; font-weight: bold;
    padding: 7px; border: none; border-right: 1px solid #3a3a3a; }}

QTabBar::tab {{ background: #e3dfd5; padding: 8px 16px; margin-right: 2px;
    border-top-left-radius: 6px; border-top-right-radius: 6px; }}
QTabBar::tab:selected {{ background: {NEGRO}; color: {DORADO}; font-weight: bold; }}
"""


def aplicar_estilo(app):
    """Aplica el mismo aspecto en cualquier PC, aunque Windows esté en modo oscuro."""
    app.setStyle("Fusion")
    paleta = QPalette()
    colores = {
        "Window": "#f4f2ee", "WindowText": NEGRO, "Base": "#ffffff",
        "AlternateBase": "#faf7ef", "Text": NEGRO, "Button": "#e9e6de",
        "ButtonText": NEGRO, "Highlight": DORADO, "HighlightedText": NEGRO,
        "ToolTipBase": "#ffffff", "ToolTipText": NEGRO, "PlaceholderText": "#8a877f",
    }
    for nombre, color in colores.items():
        paleta.setColor(getattr(QPalette.ColorRole, nombre), QColor(color))
    app.setPalette(paleta)
    app.setStyleSheet(HOJA)
