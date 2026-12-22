"""Reportes (solo admin), en 4 pestañas:
ventas por periodo, productos más vendidos, ganancias por periodo y stock crítico.
"""
from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDateEdit, QHBoxLayout, QHeaderView, QLabel,
    QMessageBox, QPushButton, QTabWidget, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from app.logic import inventario_service, ventas_service
from app.logic.permisos import PermisoDenegado

FORMATO_BD = "yyyy-MM-dd"
ERRORES = (PermisoDenegado, ventas_service.ErrorVenta, inventario_service.ErrorInventario)


def _dinero(valor):
    return f"S/ {float(valor):.2f}"


def _periodo_legible(periodo):
    """'2026-12-20' -> '20/12/2026'; '2026-12' -> '12/2026'."""
    partes = str(periodo).split("-")
    if len(partes) == 3:
        return f"{partes[2]}/{partes[1]}/{partes[0]}"
    if len(partes) == 2:
        return f"{partes[1]}/{partes[0]}"
    return str(periodo)


class _Pestana(QWidget):
    """Base de cada pestaña: filtros arriba, tabla en medio y resumen abajo."""

    COLUMNAS = []
    ESTIRABLE = 0          # columna que se estira
    CON_FECHAS = True
    CON_AGRUPAR = False    # elegir por día o por mes
    CON_CATEGORIA = False

    def __init__(self, usuario, parent=None):
        super().__init__(parent)
        self.usuario = usuario

        filtros = QHBoxLayout()
        if self.CON_FECHAS:
            hoy = QDate.currentDate()
            self.fecha_desde = QDateEdit(hoy.addDays(-30))
            self.fecha_hasta = QDateEdit(hoy)
            for campo in (self.fecha_desde, self.fecha_hasta):
                campo.setCalendarPopup(True)
                campo.setDisplayFormat("dd/MM/yyyy")
            filtros.addWidget(QLabel("Desde:"))
            filtros.addWidget(self.fecha_desde)
            filtros.addWidget(QLabel("Hasta:"))
            filtros.addWidget(self.fecha_hasta)
        if self.CON_AGRUPAR:
            self.combo_agrupar = QComboBox()
            self.combo_agrupar.addItem("Por día", "dia")
            self.combo_agrupar.addItem("Por mes", "mes")
            filtros.addWidget(QLabel("Agrupar:"))
            filtros.addWidget(self.combo_agrupar)
        if self.CON_CATEGORIA:
            self.combo_categoria = QComboBox()
            self.combo_categoria.addItem("Todas", None)
            filtros.addWidget(QLabel("Categoría:"))
            filtros.addWidget(self.combo_categoria)
        btn = QPushButton("Actualizar")
        btn.clicked.connect(self.actualizar)
        filtros.addWidget(btn)
        filtros.addStretch(1)

        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setHorizontalHeaderLabels(self.COLUMNAS)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.horizontalHeader().setSectionResizeMode(
            self.ESTIRABLE, QHeaderView.ResizeMode.Stretch
        )

        self.lbl_resumen = QLabel("")
        self.lbl_resumen.setStyleSheet("font-weight: bold; font-size: 14px;")

        capa = QVBoxLayout(self)
        capa.addLayout(filtros)
        capa.addWidget(self.tabla)
        capa.addWidget(self.lbl_resumen)

    # ---------- ayudas ----------
    def _fechas(self):
        return (
            self.fecha_desde.date().toString(FORMATO_BD),
            self.fecha_hasta.date().toString(FORMATO_BD),
        )

    def _cargar_categorias(self):
        """Rellena el filtro de categorías sin perder la selección actual."""
        actual = self.combo_categoria.currentData()
        categorias = inventario_service.listar_categorias(self.usuario)
        self.combo_categoria.clear()
        self.combo_categoria.addItem("Todas", None)
        for c in categorias:
            self.combo_categoria.addItem(c, c)
        self.combo_categoria.setCurrentIndex(max(0, self.combo_categoria.findData(actual)))

    def _llenar(self, filas, derechas=(), color=None):
        """filas: lista de listas de textos. derechas: columnas alineadas a la derecha.
        color: función(indice_fila) -> QColor o None, para resaltar filas."""
        self.tabla.setRowCount(len(filas))
        for i, fila in enumerate(filas):
            tinte = color(i) if color else None
            for j, texto in enumerate(fila):
                celda = QTableWidgetItem(str(texto))
                celda.setFlags(celda.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if j in derechas:
                    celda.setTextAlignment(
                        Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                    )
                if tinte:
                    celda.setForeground(QBrush(tinte))
                self.tabla.setItem(i, j, celda)

    def actualizar(self):
        try:
            if self.CON_CATEGORIA:
                self._cargar_categorias()
            self._consultar()
        except ERRORES as e:
            QMessageBox.warning(self, "Reportes", str(e))
        except Exception as e:
            QMessageBox.critical(self, "Error inesperado", str(e))

    def _consultar(self):
        raise NotImplementedError


class PestanaVentas(_Pestana):
    COLUMNAS = ["Periodo", "N.º de ventas", "Total vendido"]
    CON_AGRUPAR = True

    def _consultar(self):
        desde, hasta = self._fechas()
        r = ventas_service.reporte_ventas_por_periodo(
            self.usuario, desde, hasta, self.combo_agrupar.currentData()
        )
        self._llenar(
            [[_periodo_legible(f["periodo"]), f["cantidad_ventas"], _dinero(f["total"])]
             for f in r["filas"]],
            derechas={1, 2},
        )
        self.lbl_resumen.setText(
            f"{r['total_ventas']} venta(s) — Total vendido: {_dinero(r['total_importe'])}"
        )


class PestanaProductos(_Pestana):
    COLUMNAS = ["Código", "Producto", "Categoría", "Unidades vendidas", "Importe"]
    ESTIRABLE = 1
    CON_CATEGORIA = True

    def _consultar(self):
        desde, hasta = self._fechas()
        r = ventas_service.reporte_productos_mas_vendidos(
            self.usuario, desde, hasta, self.combo_categoria.currentData()
        )
        self._llenar(
            [[f["codigo"], f["nombre"], f["categoria"] or "", f["unidades"], _dinero(f["importe"])]
             for f in r["filas"]],
            derechas={3, 4},
        )
        self.lbl_resumen.setText(
            f"{len(r['filas'])} producto(s) — {r['total_unidades']} unidad(es) — "
            f"Importe: {_dinero(r['total_importe'])}"
        )


class PestanaGanancias(_Pestana):
    COLUMNAS = ["Periodo", "Ingresos", "Costo", "Ganancia"]
    CON_AGRUPAR = True

    def _consultar(self):
        desde, hasta = self._fechas()
        r = ventas_service.reporte_ganancias_por_periodo(
            self.usuario, desde, hasta, self.combo_agrupar.currentData()
        )
        self._llenar(
            [[_periodo_legible(f["periodo"]), _dinero(f["ingresos"]),
              _dinero(f["costo"]), _dinero(f["ganancia"])]
             for f in r["filas"]],
            derechas={1, 2, 3},
        )
        self.lbl_resumen.setText(
            f"Ingresos: {_dinero(r['ingresos'])} — Costo: {_dinero(r['costo'])} — "
            f"Ganancia: {_dinero(r['ganancia'])}   "
            "(se calcula con el precio de compra actual de cada producto)"
        )


class PestanaStock(_Pestana):
    COLUMNAS = ["Código", "Producto", "Categoría", "Medida", "Stock", "Mínimo", "Estado"]
    ESTIRABLE = 1
    CON_FECHAS = False

    def _consultar(self):
        productos = inventario_service.stock_critico(self.usuario)
        self._llenar(
            [[p["codigo"], p["nombre"], p["categoria"] or "", p["medida"] or "",
              p["stock"], p["stock_minimo"], p["estado"]] for p in productos],
            derechas={4, 5},
            color=lambda i: QColor("#c0392b") if productos[i]["estado"] == "Agotado"
            else QColor("#d68910"),
        )
        if productos:
            self.lbl_resumen.setText(f"{len(productos)} producto(s) con stock crítico: hay que reponer.")
        else:
            self.lbl_resumen.setText("Todo el stock está por encima del mínimo.")


class ReportesWidget(QWidget):
    def __init__(self, usuario, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self._paginas = [
            PestanaVentas(usuario), PestanaProductos(usuario),
            PestanaGanancias(usuario), PestanaStock(usuario),
        ]
        self.pestanas = QTabWidget()
        nombres = ["Ventas por periodo", "Productos más vendidos",
                   "Ganancias por periodo", "Stock crítico"]
        for pagina, nombre in zip(self._paginas, nombres):
            self.pestanas.addTab(pagina, nombre)
        self.pestanas.currentChanged.connect(lambda i: self._paginas[i].actualizar())

        capa = QVBoxLayout(self)
        capa.addWidget(QLabel("<b>Reportes</b>"))
        capa.addWidget(self.pestanas)

    def showEvent(self, evento):
        super().showEvent(evento)
        self._paginas[self.pestanas.currentIndex()].actualizar()