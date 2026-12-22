"""Copia de seguridad y restauración (solo admin)."""
from PySide6.QtCore import QStandardPaths, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.logic import backup_service as respaldo
from app.logic.permisos import PermisoDenegado

ERRORES = (respaldo.ErrorRespaldo, PermisoDenegado)
NOMBRE_ACCION = {"copia": "Copia", "restauracion": "Restauración"}


def _carpeta_documentos():
    return QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)


class RespaldoWidget(QWidget):
    def __init__(self, usuario, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self._construir()

    def _construir(self):
        self.btn_copia = QPushButton("Crear copia de seguridad")
        self.btn_copia.clicked.connect(self.crear_copia)
        self.btn_restaurar = QPushButton("Restaurar copia…")
        self.btn_restaurar.clicked.connect(self.restaurar)

        botones = QHBoxLayout()
        botones.addWidget(self.btn_copia)
        botones.addWidget(self.btn_restaurar)
        botones.addStretch(1)

        self.tabla = QTableWidget(0, 4)
        self.tabla.setHorizontalHeaderLabels(["Fecha", "Usuario", "Acción", "Archivo"])
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().setVisible(False)
        cabecera = self.tabla.horizontalHeader()
        for col in range(3):
            cabecera.setSectionResizeMode(col, QHeaderView.ResizeMode.ResizeToContents)
        cabecera.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

        capa = QVBoxLayout(self)
        capa.addWidget(QLabel("<b>Respaldo</b>"))
        capa.addWidget(QLabel("Guarda las copias fuera de esta computadora "
                              "(por ejemplo, en una memoria USB)."))
        capa.addLayout(botones)
        capa.addWidget(QLabel("Historial de copias y restauraciones"))
        capa.addWidget(self.tabla)

    def showEvent(self, evento):
        super().showEvent(evento)
        self.cargar()

    def cargar(self):
        try:
            filas = respaldo.listar_historial(self.usuario)
        except ERRORES as e:
            QMessageBox.warning(self, "Respaldo", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "Error inesperado", str(e))
            return

        self.tabla.setRowCount(len(filas))
        for fila, h in enumerate(filas):
            textos = [h["fecha"], h["nombre_usuario"],
                      NOMBRE_ACCION.get(h["accion"], h["accion"]), h["ruta"] or ""]
            for col, texto in enumerate(textos):
                celda = QTableWidgetItem(texto)
                celda.setFlags(celda.flags() & ~Qt.ItemFlag.ItemIsEditable)
                celda.setToolTip(texto)
                self.tabla.setItem(fila, col, celda)

    def crear_copia(self):
        carpeta = QFileDialog.getExistingDirectory(
            self, "Elige dónde guardar la copia", _carpeta_documentos())
        if not carpeta:
            return
        try:
            ruta = respaldo.crear_copia(self.usuario, carpeta)
        except ERRORES as e:
            QMessageBox.warning(self, "Respaldo", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "Error inesperado", str(e))
            return
        self.cargar()
        QMessageBox.information(self, "Respaldo", f"Copia creada:\n{ruta}")

    def restaurar(self):
        ruta, _filtro = QFileDialog.getOpenFileName(
            self, "Elige la copia a restaurar", _carpeta_documentos(), "Base de datos (*.db)")
        if not ruta:
            return
        try:
            respaldo.validar_archivo(ruta)   # revisar antes de preguntar
            if not self._confirmar(ruta):
                return
            previa = respaldo.restaurar(self.usuario, ruta)
        except ERRORES as e:
            QMessageBox.warning(self, "Respaldo", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "Error inesperado", str(e))
            return
        QMessageBox.information(
            self, "Restauración terminada",
            "Se restauró la copia. La aplicación se cerrará; vuelve a abrirla.\n\n"
            f"Tus datos anteriores quedaron en:\n{previa}")
        QApplication.quit()

    def _confirmar(self, ruta):
        caja = QMessageBox(self)
        caja.setWindowTitle("Confirmar restauración")
        caja.setIcon(QMessageBox.Icon.Warning)
        caja.setText(f"Se reemplazarán TODOS los datos actuales por los de:\n{ruta}\n\n"
                     "Lo registrado después de esa copia dejará de aparecer. ¿Continuar?")
        si = caja.addButton("Restaurar", QMessageBox.ButtonRole.DestructiveRole)
        no = caja.addButton("Cancelar", QMessageBox.ButtonRole.RejectRole)
        caja.setDefaultButton(no)
        caja.exec()
        return caja.clickedButton() is si