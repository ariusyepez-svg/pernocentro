"""Historial de entradas de stock: quién ingresó qué, cuánto y cuándo."""
from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QDateEdit, QDialog, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from app.logic import inventario_service
from app.logic.inventario_service import ErrorInventario
from app.logic.permisos import PermisoDenegado
from app.ui.boleta import fecha_hora

FORMATO_BD = "yyyy-MM-dd"


class HistorialEntradasDialog(QDialog):
    COLUMNAS = ["Fecha", "Hora", "Código", "Producto", "Cantidad", "Motivo", "Registrado por"]

    def __init__(self, usuario, filtro="", parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self.setWindowTitle("Historial de entradas de stock")
        self.resize(980, 560)

        hoy = QDate.currentDate()
        self.fecha_desde = QDateEdit(hoy.addDays(-30))
        self.fecha_hasta = QDateEdit(hoy)
        for campo in (self.fecha_desde, self.fecha_hasta):
            campo.setCalendarPopup(True)
            campo.setDisplayFormat("dd/MM/yyyy")
        self.txt_producto = QLineEdit(filtro)
        self.txt_producto.setPlaceholderText("Código o nombre del producto")
        self.txt_producto.setClearButtonEnabled(True)
        self.txt_producto.returnPressed.connect(self.cargar)

        btn_buscar = QPushButton("Buscar")
        btn_buscar.clicked.connect(self.cargar)
        btn_todo = QPushButton("Todo el historial")
        btn_todo.clicked.connect(self._todo)

        filtros = QHBoxLayout()
        filtros.addWidget(QLabel("Desde:"))
        filtros.addWidget(self.fecha_desde)
        filtros.addWidget(QLabel("Hasta:"))
        filtros.addWidget(self.fecha_hasta)
        filtros.addWidget(QLabel("Producto:"))
        filtros.addWidget(self.txt_producto, 1)
        filtros.addWidget(btn_buscar)
        filtros.addWidget(btn_todo)

        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setHorizontalHeaderLabels(self.COLUMNAS)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().setVisible(False)
        encabezado = self.tabla.horizontalHeader()
        encabezado.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        encabezado.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)

        self.lbl_resumen = QLabel("")
        self.lbl_resumen.setStyleSheet("font-weight: bold; font-size: 14px;")
        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.clicked.connect(self.accept)

        pie = QHBoxLayout()
        pie.addWidget(self.lbl_resumen, 1)
        pie.addWidget(btn_cerrar)

        capa = QVBoxLayout(self)
        capa.addLayout(filtros)
        capa.addWidget(self.tabla)
        capa.addLayout(pie)

        self.cargar()

    def _todo(self):
        """Muestra desde el principio hasta hoy."""
        self.fecha_desde.setDate(QDate(2000, 1, 1))
        self.fecha_hasta.setDate(QDate.currentDate())
        self.cargar()

    def cargar(self):
        try:
            r = inventario_service.listar_entradas(
                self.usuario,
                self.fecha_desde.date().toString(FORMATO_BD),
                self.fecha_hasta.date().toString(FORMATO_BD),
                self.txt_producto.text(),
            )
        except (ErrorInventario, PermisoDenegado) as e:
            QMessageBox.warning(self, "Historial de entradas", str(e))
            return
        except Exception as e:
            QMessageBox.critical(self, "Error inesperado", str(e))
            return

        self.tabla.setRowCount(len(r["filas"]))
        for i, f in enumerate(r["filas"]):
            fecha, hora = fecha_hora(f["fecha"])
            quien = f["nombre_completo"] or f["nombre_usuario"]
            textos = [fecha, hora, f["codigo"], f["nombre"], f["cantidad"], f["referencia"] or "", quien]
            for j, texto in enumerate(textos):
                celda = QTableWidgetItem(str(texto))
                celda.setFlags(celda.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if j == 4:
                    celda.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tabla.setItem(i, j, celda)
        self.lbl_resumen.setText(
            f"{r['total_entradas']} entrada(s) — {r['total_unidades']} unidad(es) ingresadas"
        )