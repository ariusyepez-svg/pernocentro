"""Pantalla de ventas: buscar producto, armar la venta, confirmarla y mostrar la boleta."""
from decimal import Decimal

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMessageBox, QPushButton, QSpinBox, QStyledItemDelegate, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.logic import inventario_service, ventas_service
from app.logic.permisos import PermisoDenegado
from app.ui.boleta import BoletaDialog


def _item(texto, derecha=False):
    """Celda de solo lectura."""
    celda = QTableWidgetItem(str(texto))
    celda.setFlags(celda.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if derecha:
        celda.setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
    return celda


def _item_editable(texto):
    """Celda de cantidad: se puede editar con un clic."""
    celda = QTableWidgetItem(str(texto))
    celda.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    celda.setToolTip("Haz clic para cambiar la cantidad")
    return celda


class DelegadoCantidad(QStyledItemDelegate):
    """Editor de la cantidad: un contador entre 1 y el stock disponible."""

    def __init__(self, carrito_de, parent=None):
        super().__init__(parent)
        self._carrito_de = carrito_de   # función que devuelve la lista de la venta

    def createEditor(self, parent, option, index):
        linea = self._carrito_de()[index.row()]
        spin = QSpinBox(parent)
        spin.setRange(1, max(1, linea["stock"]))
        return spin

    def setEditorData(self, editor, index):
        try:
            editor.setValue(int(index.data()))
        except (TypeError, ValueError):
            editor.setValue(1)
        editor.selectAll()

    def setModelData(self, editor, model, index):
        editor.interpretText()
        model.setData(index, str(editor.value()))


def _dinero(valor):
    return f"S/ {float(valor):.2f}"


def _tabla(columnas, col_estirable):
    tabla = QTableWidget(0, len(columnas))
    tabla.setHorizontalHeaderLabels(columnas)
    tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    tabla.verticalHeader().setVisible(False)
    tabla.horizontalHeader().setSectionResizeMode(
        col_estirable, QHeaderView.ResizeMode.Stretch
    )
    return tabla


class VentasWidget(QWidget):
    def __init__(self, usuario, parent=None):
        super().__init__(parent)
        self.usuario = usuario
        self.resultados = []   # productos mostrados en la tabla de búsqueda
        self.carrito = []      # líneas de la venta en curso
        self._construir()
        self._atajos()

    # ---------- construcción de la pantalla ----------
    def _construir(self):
        # Panel izquierdo: búsqueda
        self.buscador = QLineEdit()
        self.buscador.setPlaceholderText("Buscar por código o nombre (F2)")
        self.buscador.textChanged.connect(self.buscar)
        self.buscador.returnPressed.connect(self.agregar)

        self.spin_cantidad = QSpinBox()
        self.spin_cantidad.setRange(1, 100000)
        self.spin_cantidad.setValue(1)
        self.spin_cantidad.setPrefix("Cantidad: ")
        self.spin_cantidad.lineEdit().returnPressed.connect(self.agregar)

        self.btn_agregar = QPushButton("Agregar (Enter)")
        self.btn_agregar.clicked.connect(self.agregar)

        fila_busqueda = QHBoxLayout()
        fila_busqueda.addWidget(self.buscador, 1)
        fila_busqueda.addWidget(self.spin_cantidad)
        fila_busqueda.addWidget(self.btn_agregar)

        self.tabla_resultados = _tabla(
            ["Código", "Producto", "Medida", "Stock", "Precio"], 1
        )
        self.tabla_resultados.itemDoubleClicked.connect(lambda _: self.agregar())

        izq = QVBoxLayout()
        izq.addWidget(QLabel("<b>Productos</b>"))
        izq.addLayout(fila_busqueda)
        izq.addWidget(self.tabla_resultados)

        # Panel derecho: venta en curso
        self.tabla_venta = _tabla(
            ["Código", "Producto", "Cant.", "Precio", "Subtotal"], 1
        )
        # La columna "Cant." se edita con un clic
        self.tabla_venta.setItemDelegateForColumn(2, DelegadoCantidad(lambda: self.carrito, self))
        self.tabla_venta.cellClicked.connect(self._clic_en_venta)
        self.tabla_venta.itemChanged.connect(self._cantidad_editada)

        # Datos del cliente para la boleta (opcionales)
        self.txt_nombre = QLineEdit()
        self.txt_nombre.setPlaceholderText("Nombre del cliente")
        self.txt_apellido = QLineEdit()
        self.txt_apellido.setPlaceholderText("Apellido del cliente")
        fila_cliente = QHBoxLayout()
        fila_cliente.addWidget(QLabel("Cliente:"))
        fila_cliente.addWidget(self.txt_nombre)
        fila_cliente.addWidget(self.txt_apellido)

        self.lbl_total = QLabel("Total: S/ 0.00")
        fuente = QFont()
        fuente.setPointSize(20)
        fuente.setBold(True)
        self.lbl_total.setFont(fuente)
        self.lbl_total.setAlignment(Qt.AlignmentFlag.AlignRight)

        self.btn_quitar = QPushButton("Quitar línea (Supr)")
        self.btn_quitar.clicked.connect(self.quitar_linea)
        self.btn_cancelar = QPushButton("Cancelar venta")
        self.btn_cancelar.clicked.connect(self.cancelar)
        self.btn_confirmar = QPushButton("Confirmar venta (F10)")
        self.btn_confirmar.clicked.connect(self.confirmar)

        botones = QHBoxLayout()
        botones.addWidget(self.btn_quitar)
        botones.addWidget(self.btn_cancelar)
        botones.addStretch(1)
        botones.addWidget(self.btn_confirmar)

        der = QVBoxLayout()
        der.addWidget(QLabel("<b>Venta en curso</b>"))
        der.addWidget(self.tabla_venta)
        der.addLayout(fila_cliente)
        der.addWidget(self.lbl_total)
        der.addLayout(botones)

        principal = QHBoxLayout(self)
        principal.addLayout(izq, 5)
        principal.addLayout(der, 6)

    def _atajos(self):
        def atajo(tecla, destino, funcion, contexto):
            s = QShortcut(QKeySequence(tecla), destino)
            s.setContext(contexto)
            s.activated.connect(funcion)

        ventana = Qt.ShortcutContext.WidgetWithChildrenShortcut
        solo = Qt.ShortcutContext.WidgetShortcut
        atajo(Qt.Key.Key_F2, self, self.ir_a_busqueda, ventana)
        atajo(Qt.Key.Key_F10, self, self.confirmar, ventana)
        atajo(Qt.Key.Key_Delete, self.tabla_venta, self.quitar_linea, solo)
        atajo(Qt.Key.Key_Return, self.tabla_resultados, self.agregar, solo)
        atajo(Qt.Key.Key_Enter, self.tabla_resultados, self.agregar, solo)
        atajo(Qt.Key.Key_Down, self.buscador, lambda: self._mover(1), solo)
        atajo(Qt.Key.Key_Up, self.buscador, lambda: self._mover(-1), solo)

    # ---------- eventos ----------
    def showEvent(self, evento):
        super().showEvent(evento)
        self.buscar()
        self.ir_a_busqueda()

    # ---------- búsqueda ----------
    def ir_a_busqueda(self):
        self.buscador.setFocus()
        self.buscador.selectAll()

    def buscar(self):
        try:
            self.resultados = inventario_service.listar_productos(
                self.usuario, self.buscador.text().strip()
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No se pudo buscar: {e}")
            return
        self.tabla_resultados.setRowCount(len(self.resultados))
        for fila, p in enumerate(self.resultados):
            self.tabla_resultados.setItem(fila, 0, _item(p["codigo"]))
            self.tabla_resultados.setItem(fila, 1, _item(p["nombre"]))
            self.tabla_resultados.setItem(fila, 2, _item(p["medida"] or ""))
            self.tabla_resultados.setItem(fila, 3, _item(p["stock"], True))
            self.tabla_resultados.setItem(
                fila, 4, _item(_dinero(p["precio_venta"]), True)
            )
        if self.resultados:
            self.tabla_resultados.selectRow(0)

    def _mover(self, paso):
        total = self.tabla_resultados.rowCount()
        if total == 0:
            return
        fila = self.tabla_resultados.currentRow()
        nueva = max(0, min(total - 1, fila + paso))
        self.tabla_resultados.selectRow(nueva)

    # ---------- carrito ----------
    def agregar(self):
        fila = self.tabla_resultados.currentRow()
        if fila < 0 or fila >= len(self.resultados):
            QMessageBox.information(
                self, "Ventas", "Busca y selecciona un producto primero."
            )
            return
        p = self.resultados[fila]
        cantidad = self.spin_cantidad.value()

        linea = next((l for l in self.carrito if l["producto_id"] == p["id"]), None)
        ya_en_venta = linea["cantidad"] if linea else 0
        if ya_en_venta + cantidad > p["stock"]:
            QMessageBox.warning(
                self, "Stock insuficiente",
                f"{p['nombre']}: hay {p['stock']} en stock y ya tienes "
                f"{ya_en_venta} en esta venta.",
            )
            return

        if linea:
            linea["cantidad"] += cantidad
            linea["stock"] = p["stock"]
        else:
            self.carrito.append({
                "producto_id": p["id"],
                "codigo": p["codigo"],
                "nombre": p["nombre"],
                "precio": p["precio_venta"],
                "cantidad": cantidad,
                "stock": p["stock"],
            })
        self.refrescar_venta()
        self.spin_cantidad.setValue(1)
        self.buscador.clear()      # dispara buscar()
        self.ir_a_busqueda()

    def refrescar_venta(self):
        self.tabla_venta.blockSignals(True)   # no disparar itemChanged al redibujar
        self.tabla_venta.setRowCount(len(self.carrito))
        subtotales = []
        for fila, l in enumerate(self.carrito):
            sub = ventas_service.calcular_subtotal(l["precio"], l["cantidad"])
            subtotales.append(sub)
            self.tabla_venta.setItem(fila, 0, _item(l["codigo"]))
            self.tabla_venta.setItem(fila, 1, _item(l["nombre"]))
            self.tabla_venta.setItem(fila, 2, _item_editable(l["cantidad"]))
            self.tabla_venta.setItem(fila, 3, _item(_dinero(l["precio"]), True))
            self.tabla_venta.setItem(fila, 4, _item(_dinero(sub), True))
        self.tabla_venta.blockSignals(False)
        total = ventas_service.calcular_total(subtotales) if subtotales else Decimal("0")
        self.lbl_total.setText(f"Total: {_dinero(total)}")

    def _clic_en_venta(self, fila, columna):
        if columna == 2 and fila < len(self.carrito):
            self.tabla_venta.editItem(self.tabla_venta.item(fila, columna))

    def _cantidad_editada(self, celda):
        if celda.column() != 2 or celda.row() >= len(self.carrito):
            return
        linea = self.carrito[celda.row()]
        try:
            nueva = int(celda.text().strip())
        except ValueError:
            nueva = 0
        if nueva < 1 or nueva > linea["stock"]:
            QMessageBox.warning(
                self, "Cantidad no válida",
                f"{linea['nombre']}: la cantidad debe estar entre 1 y {linea['stock']}.",
            )
        else:
            linea["cantidad"] = nueva
        QTimer.singleShot(0, self.refrescar_venta)   # redibuja subtotal y total

    def quitar_linea(self):
        fila = self.tabla_venta.currentRow()
        if fila < 0 or fila >= len(self.carrito):
            return
        del self.carrito[fila]
        self.refrescar_venta()

    def cancelar(self):
        if not self.carrito:
            return
        r = QMessageBox.question(
            self, "Cancelar venta", "¿Descartar la venta en curso?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if r == QMessageBox.StandardButton.Yes:
            self._limpiar()

    def _limpiar(self):
        self.carrito = []
        self.txt_nombre.clear()
        self.txt_apellido.clear()
        self.refrescar_venta()
        self.buscar()
        self.ir_a_busqueda()

    # ---------- confirmar ----------
    def confirmar(self):
        if not self.carrito:
            QMessageBox.information(self, "Ventas", "No hay productos en la venta.")
            return

        total_txt = self.lbl_total.text().replace("Total: ", "")
        caja = QMessageBox(self)
        caja.setWindowTitle("Confirmar venta")
        caja.setIcon(QMessageBox.Icon.Question)
        caja.setText(f"¿Registrar la venta por {total_txt}?")
        btn_si = caja.addButton("Confirmar", QMessageBox.ButtonRole.AcceptRole)
        caja.addButton("Volver", QMessageBox.ButtonRole.RejectRole)
        caja.exec()
        if caja.clickedButton() is not btn_si:
            return

        items = [
            {"producto_id": l["producto_id"], "cantidad": l["cantidad"]}
            for l in self.carrito
        ]
        try:
            res = ventas_service.registrar_venta(self.usuario, items)
        except (ventas_service.ErrorVenta, PermisoDenegado) as e:
            QMessageBox.warning(self, "No se pudo registrar", str(e))
            self.buscar()
            return
        except Exception as e:
            QMessageBox.critical(self, "Error inesperado", str(e))
            return

        # La venta ya quedó guardada: ahora se muestra la boleta virtual
        cliente = f"{self.txt_nombre.text().strip()} {self.txt_apellido.text().strip()}".strip()
        try:
            boleta = ventas_service.obtener_boleta(self.usuario, res["venta_id"])
        except Exception as e:
            QMessageBox.warning(
                self, "Venta registrada",
                f"La venta N.º {res['venta_id']} se guardó, pero no se pudo "
                f"mostrar la boleta: {e}",
            )
        else:
            BoletaDialog(boleta, cliente, self).exec()
        self._limpiar()