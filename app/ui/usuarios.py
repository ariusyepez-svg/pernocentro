"""Gestión de usuarios (solo admin): crear, activar/desactivar, cambiar rol y restablecer contraseña."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QFormLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from app.logic import auth
from app.logic.permisos import PermisoDenegado

ERRORES = (auth.ErrorUsuario, PermisoDenegado)
NOMBRE_ROL = {"admin": "Administrador", "vendedor": "Vendedor"}


# ---------- diálogos ----------
class _Dialogo(QDialog):
    """Formulario con botones Guardar / Cancelar y una línea para mostrar errores."""

    def __init__(self, titulo, parent=None):
        super().__init__(parent)
        self.setWindowTitle(titulo)
        self.setModal(True)
        self.formulario = QFormLayout()

        self.lbl_error = QLabel("")
        self.lbl_error.setWordWrap(True)
        self.lbl_error.setStyleSheet("color: #c0392b;")

        btn_guardar = QPushButton("Guardar")
        btn_guardar.setDefault(True)
        btn_guardar.clicked.connect(self._guardar)
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.clicked.connect(self.reject)
        botones = QHBoxLayout()
        botones.addStretch(1)
        botones.addWidget(btn_guardar)
        botones.addWidget(btn_cancelar)

        capa = QVBoxLayout(self)
        capa.addLayout(self.formulario)
        capa.addWidget(self.lbl_error)
        capa.addLayout(botones)

    def _guardar(self):
        error = self.validar()
        if error:
            self.lbl_error.setText(error)
            return
        self.accept()

    def validar(self):
        return None


def _campo_clave(placeholder):
    campo = QLineEdit()
    campo.setEchoMode(QLineEdit.EchoMode.Password)
    campo.setPlaceholderText(placeholder)
    return campo


class DialogoNuevoUsuario(_Dialogo):
    def __init__(self, parent=None):
        super().__init__("Nuevo usuario", parent)
        self.txt_usuario = QLineEdit()
        self.txt_usuario.setPlaceholderText("Ej.: maria")
        self.txt_nombre = QLineEdit()
        self.txt_nombre.setPlaceholderText("Ej.: María Pérez")
        self.combo_rol = QComboBox()
        self.combo_rol.addItem("Vendedor", "vendedor")
        self.combo_rol.addItem("Administrador", "admin")
        self.txt_clave = _campo_clave("Mínimo 6 caracteres")
        self.txt_clave2 = _campo_clave("Repite la contraseña")
        self.formulario.addRow("Usuario:", self.txt_usuario)
        self.formulario.addRow("Nombre completo:", self.txt_nombre)
        self.formulario.addRow("Rol:", self.combo_rol)
        self.formulario.addRow("Contraseña:", self.txt_clave)
        self.formulario.addRow("Repetir contraseña:", self.txt_clave2)

    def validar(self):
        if self.txt_clave.text() != self.txt_clave2.text():
            return "Las contraseñas no coinciden."
        return None

    def datos(self):
        return (self.txt_usuario.text(), self.txt_nombre.text(),
                self.txt_clave.text(), self.combo_rol.currentData())


class DialogoRol(_Dialogo):
    def __init__(self, nombre, rol_actual, parent=None):
        super().__init__("Cambiar rol", parent)
        self.combo_rol = QComboBox()
        self.combo_rol.addItem("Vendedor", "vendedor")
        self.combo_rol.addItem("Administrador", "admin")
        self.combo_rol.setCurrentIndex(self.combo_rol.findData(rol_actual))
        self.formulario.addRow(QLabel(f"Usuario: <b>{nombre}</b>"))
        self.formulario.addRow("Nuevo rol:", self.combo_rol)

    def rol(self):
        return self.combo_rol.currentData()


class DialogoContrasena(_Dialogo):
    def __init__(self, nombre, parent=None):
        super().__init__("Restablecer contraseña", parent)
        self.txt_clave = _campo_clave("Mínimo 6 caracteres")
        self.txt_clave2 = _campo_clave("Repite la contraseña")
        self.formulario.addRow(QLabel(f"Usuario: <b>{nombre}</b>"))
        self.formulario.addRow("Contraseña nueva:", self.txt_clave)
        self.formulario.addRow("Repetir contraseña:", self.txt_clave2)

    def validar(self):
        if self.txt_clave.text() != self.txt_clave2.text():
            return "Las contraseñas no coinciden."
        return None

    def clave(self):
        return self.txt_clave.text()


# ---------- pantalla ----------
class UsuariosWidget(QWidget):
    def __init__(self, usuario, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self.usuarios = []  # lista que muestra la tabla
        self._construir()

    def _construir(self):
        self.tabla = QTableWidget(0, 4)
        self.tabla.setHorizontalHeaderLabels(["Usuario", "Nombre completo", "Rol", "Estado"])
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabla.itemSelectionChanged.connect(self._actualizar_botones)

        self.btn_nuevo = QPushButton("Nuevo usuario")
        self.btn_nuevo.clicked.connect(self.nuevo)
        self.btn_estado = QPushButton("Desactivar")
        self.btn_estado.clicked.connect(self.alternar_estado)
        self.btn_rol = QPushButton("Cambiar rol")
        self.btn_rol.clicked.connect(self.cambiar_rol)
        self.btn_clave = QPushButton("Restablecer contraseña")
        self.btn_clave.clicked.connect(self.restablecer)

        botones = QHBoxLayout()
        for b in (self.btn_nuevo, self.btn_estado, self.btn_rol, self.btn_clave):
            botones.addWidget(b)
        botones.addStretch(1)

        capa = QVBoxLayout(self)
        capa.addWidget(QLabel("<b>Usuarios</b>"))
        capa.addLayout(botones)
        capa.addWidget(self.tabla)
        self._actualizar_botones()

    def showEvent(self, evento):
        super().showEvent(evento)
        self.cargar()

    # ---------- datos ----------
    def cargar(self, seleccionar_id=None):
        if seleccionar_id is None:
            actual = self._seleccionado()
            seleccionar_id = actual["id"] if actual else None
        try:
            self.usuarios = auth.listar_usuarios(self.usuario)
        except ERRORES as e:
            QMessageBox.warning(self, "Usuarios", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "Error inesperado", str(e))
            return

        self.tabla.setRowCount(len(self.usuarios))
        for fila, u in enumerate(self.usuarios):
            nombre = u["nombre_usuario"] + (" (tú)" if u["id"] == self.usuario["id"] else "")
            textos = [nombre, u["nombre_completo"] or "", NOMBRE_ROL.get(u["rol"], u["rol"]),
                      "Activo" if u["activo"] else "Desactivado"]
            for col, texto in enumerate(textos):
                celda = QTableWidgetItem(texto)
                celda.setFlags(celda.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if not u["activo"]:
                    celda.setForeground(QBrush(QColor("#888888")))
                self.tabla.setItem(fila, col, celda)
            if u["id"] == seleccionar_id:
                self.tabla.selectRow(fila)
        self._actualizar_botones()

    def _seleccionado(self):
        fila = self.tabla.currentRow()
        if 0 <= fila < len(self.usuarios) and self.tabla.selectedItems():
            return self.usuarios[fila]
        return None

    def _actualizar_botones(self):
        u = self._seleccionado()
        for b in (self.btn_estado, self.btn_rol, self.btn_clave):
            b.setEnabled(u is not None)
        self.btn_estado.setText("Activar" if (u and not u["activo"]) else "Desactivar")

    # ---------- ayudas ----------
    def _confirmar(self, texto, boton_si):
        caja = QMessageBox(self)
        caja.setWindowTitle("Confirmar")
        caja.setIcon(QMessageBox.Icon.Question)
        caja.setText(texto)
        si = caja.addButton(boton_si, QMessageBox.ButtonRole.AcceptRole)
        caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.exec()
        return caja.clickedButton() is si

    def _ejecutar(self, accion, mensaje_ok, seleccionar_id=None):
        """Llama a la lógica, muestra el error o el aviso de éxito y recarga la tabla."""
        try:
            accion()
        except ERRORES as e:
            QMessageBox.warning(self, "Usuarios", str(e))
            return False
        except Exception as e:
            QMessageBox.critical(self, "Error inesperado", str(e))
            return False
        self.cargar(seleccionar_id)
        if mensaje_ok:
            QMessageBox.information(self, "Usuarios", mensaje_ok)
        return True

    # ---------- acciones ----------
    def nuevo(self):
        dialogo = DialogoNuevoUsuario(self)
        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return
        datos = dialogo.datos()
        # Si la lógica rechaza algún dato, se vuelve a abrir el formulario para corregirlo
        try:
            nuevo_id = auth.crear_usuario(self.usuario, *datos)
        except ERRORES as e:
            QMessageBox.warning(self, "No se pudo crear el usuario", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "Error inesperado", str(e))
            return
        self.cargar(nuevo_id)
        QMessageBox.information(self, "Usuarios", f"Usuario «{datos[0].strip()}» creado.")

    def alternar_estado(self):
        u = self._seleccionado()
        if u is None:
            return
        activar = not u["activo"]
        verbo = "activar" if activar else "desactivar"
        if not self._confirmar(f"¿Quieres {verbo} al usuario «{u['nombre_usuario']}»?",
                               "Activar" if activar else "Desactivar"):
            return
        self._ejecutar(
            lambda: auth.establecer_activo(self.usuario, u["id"], activar),
            f"Usuario {'activado' if activar else 'desactivado'}.", u["id"],
        )

    def cambiar_rol(self):
        u = self._seleccionado()
        if u is None:
            return
        dialogo = DialogoRol(u["nombre_usuario"], u["rol"], self)
        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return
        self._ejecutar(
            lambda: auth.cambiar_rol(self.usuario, u["id"], dialogo.rol()),
            "Rol actualizado.", u["id"],
        )

    def restablecer(self):
        u = self._seleccionado()
        if u is None:
            return
        dialogo = DialogoContrasena(u["nombre_usuario"], self)
        if dialogo.exec() != QDialog.DialogCode.Accepted:
            return
        self._ejecutar(
            lambda: auth.restablecer_contrasena(self.usuario, u["id"], dialogo.clave()),
            "Contraseña restablecida.", u["id"],
        )