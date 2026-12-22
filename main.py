"""Punto de entrada: python main.py"""
import sys

from PySide6.QtCore import QLibraryInfo, QTranslator
from PySide6.QtWidgets import QApplication

from app.data.inicializar import inicializar_base
from app.logic import auth
from app.ui.login import LoginWindow
from app.ui.menu_principal import MenuPrincipal


class Aplicacion:
    def __init__(self):
        self.login = None
        self.menu = None

    def mostrar_login(self):
        self.login = LoginWindow()
        self.login.login_exitoso.connect(self.abrir_menu)
        self.login.show()

    def abrir_menu(self, usuario):
        self.menu = MenuPrincipal(usuario)
        self.menu.cerrar_sesion.connect(self.volver_al_login)
        self.menu.showMaximized()
        self.login.close()

    def volver_al_login(self):
        auth.cerrar_sesion()
        menu_anterior = self.menu
        self.mostrar_login()          # se muestra primero para que la app no se cierre
        menu_anterior.close()
        self.menu = None


def main():
    inicializar_base()  # crea la base y el usuario admin si hace falta
    app = QApplication(sys.argv)

    # Botones estándar de Qt (Sí / No / Aceptar / Cancelar) en español
    traductor = QTranslator()
    carpeta = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
    if traductor.load("qtbase_es", carpeta):
        app.installTranslator(traductor)

    aplicacion = Aplicacion()
    aplicacion.mostrar_login()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()