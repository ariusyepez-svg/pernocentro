"""Historial de ventas (solo admin): filtros por fecha y vendedor, y ver la boleta."""
from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDateEdit, QHBoxLayout, QHeaderView, QLabel,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.logic import ventas_service
from app.logic.permisos import PermisoDenegado
from app.ui.boleta import BoletaDialog, fecha_hora, numero_boleta

FORMATO_BD = "yyyy-MM-dd"


def _celda(texto, derecha=False):
    celda = QTableWidgetItem(str(texto))
    celda.setFlags(celda.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if derecha:
        celda.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return celda


class HistorialVentasWidget(QWidget):
    def __init__(self, usuario, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self._construir()

    def _construir(self):
        hoy = QDate.currentDate()
        self.fecha_desde = QDateEdit(hoy.addDays(-30))
        self.fecha_hasta = QDateEdit(hoy)
        for campo in (self.fecha_desde, self.fecha_hasta):
            campo.setCalendarPopup(True)
            campo.setDisplayFormat("dd/MM/yyyy")

        self.combo_usuario = QComboBox()
        self.combo_usuario.addItem("Todos", None)

        btn_buscar = QPushButton("Buscar")
        btn_buscar.clicked.connect(self.cargar)
        btn_hoy = QPushButton("Hoy")
        btn_hoy.clicked.connect(self._solo_hoy)

        filtros = QHBoxLayout()
        filtros.addWidget(QLabel("Desde:"))
        filtros.addWidget(self.fecha_desde)
        filtros.addWidget(QLabel("Hasta:"))
        filtros.addWidget(self.fecha_hasta)
        filtros.addWidget(QLabel("Vendedor:"))
        filtros.addWidget(self.combo_usuario)
        filtros.addWidget(btn_buscar)
        filtros.addWidget(btn_hoy)
        filtros.addStretch(1)

        self.tabla = QTableWidget(0, 5)
        self.tabla.setHorizontalHeaderLabels(["Boleta", "Fecha", "Hora", "Vendedor", "Total"])
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.tabla.itemDoubleClicked.connect(lambda _: self.ver_boleta())

        self.lbl_resumen = QLabel("")
        self.lbl_resumen.setStyleSheet("font-weight: bold; font-size: 14px;")
        btn_ver = QPushButton("Ver boleta")
        btn_ver.clicked.connect(self.ver_boleta)

        pie = QHBoxLayout()
        pie.addWidget(self.lbl_resumen, 1)
        pie.addWidget(btn_ver)

        capa = QVBoxLayout(self)
        capa.addWidget(QLabel("<b>Historial de ventas</b>"))
        capa.addLayout(filtros)
        capa.addWidget(self.tabla)
        capa.addLayout(pie)

    # ---------- eventos ----------
    def showEvent(self, evento):
        super().showEvent(evento)
        self._cargar_vendedores()
        self.cargar()

    # ---------- datos ----------
    def _cargar_vendedores(self):
        """Rellena el filtro de vendedores sin perder la selección actual."""
        actual = self.combo_usuario.currentData()
        try:
            usuarios = ventas_service.listar_vendedores(self.usuario)
        except (PermisoDenegado, ventas_service.ErrorVenta) as e:
            QMessageBox.warning(self, "Historial", str(e))
            return
        self.combo_usuario.blockSignals(True)
        self.combo_usuario.clear()
        self.combo_usuario.addItem("Todos", None)
        for u in usuarios:
            texto = u["nombre_completo"] or u["nombre_usuario"]
            self.combo_usuario.addItem(f"{texto} ({u['nombre_usuario']})", u["id"])
        indice = self.combo_usuario.findData(actual)
        self.combo_usuario.setCurrentIndex(max(0, indice))
        self.combo_usuario.blockSignals(False)

    def _solo_hoy(self):
        hoy = QDate.currentDate()
        self.fecha_desde.setDate(hoy)
        self.fecha_hasta.setDate(hoy)
        self.cargar()

    def cargar(self):
        try:
            ventas = ventas_service.listar_ventas(
                self.usuario,
                self.fecha_desde.date().toString(FORMATO_BD),
                self.fecha_hasta.date().toString(FORMATO_BD),
                self.combo_usuario.currentData(),
            )
        except (PermisoDenegado, ventas_service.ErrorVenta) as e:
            QMessageBox.warning(self, "Historial", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "Error inesperado", str(e))
            return

        self.tabla.setRowCount(len(ventas))
        for fila, v in enumerate(ventas):
            fecha, hora = fecha_hora(v["fecha"])
            primera = _celda(numero_boleta(v["id"]))
            primera.setData(Qt.ItemDataRole.UserRole, v["id"])  # id de la venta
            self.tabla.setItem(fila, 0, primera)
            self.tabla.setItem(fila, 1, _celda(fecha))
            self.tabla.setItem(fila, 2, _celda(hora))
            self.tabla.setItem(fila, 3, _celda(v["nombre_completo"] or v["nombre_usuario"]))
            self.tabla.setItem(fila, 4, _celda(f"S/ {v['total']:.2f}", True))

        total = ventas_service.calcular_total(v["total"] for v in ventas)
        self.lbl_resumen.setText(f"{len(ventas)} venta(s) — Total vendido: S/ {total:.2f}")

    # ---------- acciones ----------
    def ver_boleta(self):
        fila = self.tabla.currentRow()
        if fila < 0:
            QMessageBox.information(self, "Historial", "Selecciona una venta de la lista.")
            return
        venta_id = self.tabla.item(fila, 0).data(Qt.ItemDataRole.UserRole)
        try:
            boleta = ventas_service.obtener_boleta(self.usuario, venta_id)
        except (PermisoDenegado, ventas_service.ErrorVenta) as e:
            QMessageBox.warning(self, "Historial", str(e))
            return
        # cliente=None: la base no guarda el nombre del cliente, así que no se muestra
        BoletaDialog(boleta, None, self).exec()