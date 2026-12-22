"""Pantalla de inicio de sesión."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFormLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget,
)

from app.logic import auth
from app.ui.estilo import RUTA_LOGO

ESTILO_NORMAL = ""
ESTILO_ERROR = "border: 2px solid #ff5252;"


class LoginWindow(QWidget):
    """Pide usuario y contraseña. Emite login_exitoso(usuario) si son correctos."""

    login_exitoso = Signal(dict)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pernocentro Emanuel - Iniciar sesión")
        self.setObjectName("login")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedWidth(380)

        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        logo.setPixmap(QPixmap(RUTA_LOGO).scaled(
            300, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        subtitulo = QLabel("Inicia sesión para continuar")
        subtitulo.setAlignment(Qt.AlignCenter)

        self.txt_usuario = QLineEdit()
        self.txt_usuario.setPlaceholderText("Usuario")
        self.txt_contrasena = QLineEdit()
        self.txt_contrasena.setPlaceholderText("Contraseña")
        self.txt_contrasena.setEchoMode(QLineEdit.Password)

        formulario = QFormLayout()
        formulario.addRow("Usuario:", self.txt_usuario)
        formulario.addRow("Contraseña:", self.txt_contrasena)

        self.lbl_error = QLabel("")
        self.lbl_error.setObjectName("error")
        self.lbl_error.setWordWrap(True)
        self.lbl_error.setAlignment(Qt.AlignCenter)

        self.btn_ingresar = QPushButton("Ingresar")
        self.btn_ingresar.setDefault(True)

        disposicion = QVBoxLayout(self)
        disposicion.setContentsMargins(24, 24, 24, 24)
        disposicion.setSpacing(12)
        disposicion.addWidget(logo)
        disposicion.addWidget(subtitulo)
        disposicion.addLayout(formulario)
        disposicion.addWidget(self.lbl_error)
        disposicion.addWidget(self.btn_ingresar)

        self.btn_ingresar.clicked.connect(self._ingresar)
        self.txt_usuario.returnPressed.connect(self.txt_contrasena.setFocus)
        self.txt_contrasena.returnPressed.connect(self._ingresar)
        self.txt_usuario.setFocus()

    def _marcar_campos(self, usuario_mal, contrasena_mal):
        self.txt_usuario.setStyleSheet(ESTILO_ERROR if usuario_mal else ESTILO_NORMAL)
        self.txt_contrasena.setStyleSheet(ESTILO_ERROR if contrasena_mal else ESTILO_NORMAL)

    def _ingresar(self):
        usuario = self.txt_usuario.text().strip()
        contrasena = self.txt_contrasena.text()

        # Validación visual de campos vacíos
        self._marcar_campos(not usuario, not contrasena)
        if not usuario or not contrasena:
            self.lbl_error.setText("Completa el usuario y la contraseña.")
            return

        try:
            datos = auth.iniciar_sesion(usuario, contrasena)
        except auth.ErrorAutenticacion as error:
            self.lbl_error.setText(str(error))
            self.txt_contrasena.clear()
            self.txt_contrasena.setFocus()
            return

        self.lbl_error.setText("")
        self.txt_contrasena.clear()
        self.login_exitoso.emit(datos)
