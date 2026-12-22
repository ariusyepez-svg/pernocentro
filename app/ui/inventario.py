"""Pantalla de inventario: registro de productos, listado, búsqueda y entradas de stock.

Clase para el menú: InventarioWidget(usuario).
Los botones que el rol no puede usar no se crean (y la lógica también lo valida).
"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
    QLineEdit, QMessageBox, QPushButton, QSpinBox, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

from app.logic import inventario_service
from app.logic.inventario_service import ErrorInventario
from app.logic.permisos import PermisoDenegado, tiene_permiso
from app.ui.historial_entradas import HistorialEntradasDialog

COLOR_STOCK_BAJO = QColor("#FFE0B2")
COLOR_TEXTO = QColor("#000000")
ERRORES = (ErrorInventario, PermisoDenegado)


def _aviso(padre, icono, titulo, texto):
    """Mensaje con botón en español."""
    caja = QMessageBox(icono, titulo, texto, parent=padre)
    caja.addButton("Aceptar", QMessageBox.AcceptRole)
    caja.exec()


class ItemNumerico(QTableWidgetItem):
    """Celda que muestra un texto pero se ordena por su valor numérico."""

    def __init__(self, valor, texto):
        super().__init__(texto)
        self._valor = valor
        self.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

    def __lt__(self, otro):
        return self._valor < otro._valor


class FormularioProducto(QWidget):
    """Campos de un producto. Con con_stock=True incluye el stock inicial.

    horizontal=True los acomoda en 2 filas de 4 campos (para usarlo bajo la tabla).
    """

    def __init__(self, categorias, con_stock, horizontal=False):
        super().__init__()
        self.txt_codigo = QLineEdit()
        self.txt_codigo.setPlaceholderText("Ej.: PRN-001")
        self.txt_nombre = QLineEdit()
        self.cmb_categoria = QComboBox()
        self.cmb_categoria.setEditable(True)
        self.cmb_categoria.setInsertPolicy(QComboBox.NoInsert)
        self.cmb_categoria.addItems(categorias)
        self.cmb_categoria.setCurrentIndex(-1)
        self.txt_medida = QLineEdit()
        self.txt_medida.setPlaceholderText('Ej.: 3/8" x 2"')
        self.spin_stock = QSpinBox() if con_stock else None
        self.spin_stock_minimo = QSpinBox()
        self.spin_precio_compra = QDoubleSpinBox()
        self.spin_precio_venta = QDoubleSpinBox()

        for spin in (self.spin_stock, self.spin_stock_minimo):
            if spin is not None:
                spin.setRange(0, 1_000_000)
        for spin in (self.spin_precio_compra, self.spin_precio_venta):
            spin.setRange(0, 1_000_000)
            spin.setDecimals(2)

        fila1 = [
            ("Código:", self.txt_codigo), ("Nombre:", self.txt_nombre),
            ("Categoría:", self.cmb_categoria), ("Medida:", self.txt_medida),
        ]
        fila2 = []
        if self.spin_stock is not None:
            fila2.append(("Stock inicial:", self.spin_stock))
        fila2 += [
            ("Stock mínimo:", self.spin_stock_minimo),
            ("Precio compra:", self.spin_precio_compra),
            ("Precio venta:", self.spin_precio_venta),
        ]

        if horizontal:
            rejilla = QGridLayout(self)
            rejilla.setContentsMargins(0, 0, 0, 0)
            for numero, grupo in enumerate((fila1, fila2)):
                for columna, (texto, campo) in enumerate(grupo):
                    rejilla.addWidget(QLabel(texto), numero * 2, columna)
                    rejilla.addWidget(campo, numero * 2 + 1, columna)
            for columna in range(4):
                rejilla.setColumnStretch(columna, 1)
        else:
            formulario = QFormLayout(self)
            formulario.setContentsMargins(0, 0, 0, 0)
            for texto, campo in fila1 + fila2:
                formulario.addRow(texto, campo)

    def datos(self):
        datos = {
            "codigo": self.txt_codigo.text(),
            "nombre": self.txt_nombre.text(),
            "categoria": self.cmb_categoria.currentText(),
            "medida": self.txt_medida.text(),
            "stock_minimo": self.spin_stock_minimo.value(),
            "precio_compra": self.spin_precio_compra.value(),
            "precio_venta": self.spin_precio_venta.value(),
        }
        if self.spin_stock is not None:
            datos["stock"] = self.spin_stock.value()
        return datos

    def cargar(self, producto):
        self.txt_codigo.setText(producto["codigo"])
        self.txt_nombre.setText(producto["nombre"])
        self.cmb_categoria.setCurrentText(producto["categoria"] or "")
        self.txt_medida.setText(producto["medida"] or "")
        self.spin_stock_minimo.setValue(producto["stock_minimo"])
        self.spin_precio_compra.setValue(producto["precio_compra"] or 0)
        self.spin_precio_venta.setValue(producto["precio_venta"] or 0)

    def limpiar(self):
        self.txt_codigo.clear()
        self.txt_nombre.clear()
        self.cmb_categoria.setCurrentIndex(-1)
        self.cmb_categoria.clearEditText()
        self.txt_medida.clear()
        if self.spin_stock is not None:
            self.spin_stock.setValue(0)
        self.spin_stock_minimo.setValue(0)
        self.spin_precio_compra.setValue(0)
        self.spin_precio_venta.setValue(0)


def _botones_dialogo(dialogo, texto_ok):
    botones = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    botones.button(QDialogButtonBox.Ok).setText(texto_ok)
    botones.button(QDialogButtonBox.Cancel).setText("Cancelar")
    botones.accepted.connect(dialogo.accept)
    botones.rejected.connect(dialogo.reject)
    return botones


class EntradaDialog(QDialog):
    """Pide la cantidad (y un motivo opcional) de una entrada de stock."""

    def __init__(self, producto, padre=None):
        super().__init__(padre)
        self.setWindowTitle("Registrar entrada de stock")
        self.spin_cantidad = QSpinBox()
        self.spin_cantidad.setRange(1, 1_000_000)
        self.txt_referencia = QLineEdit()
        self.txt_referencia.setPlaceholderText("Ej.: compra al proveedor (opcional)")

        formulario = QFormLayout()
        formulario.addRow("Producto:", QLabel(f"{producto['codigo']} - {producto['nombre']}"))
        formulario.addRow("Stock actual:", QLabel(str(producto["stock"])))
        formulario.addRow("Cantidad a ingresar:", self.spin_cantidad)
        formulario.addRow("Motivo:", self.txt_referencia)

        disposicion = QVBoxLayout(self)
        disposicion.addLayout(formulario)
        disposicion.addWidget(_botones_dialogo(self, "Registrar entrada"))

    def cantidad(self):
        return self.spin_cantidad.value()

    def referencia(self):
        return self.txt_referencia.text()


class EditarProductoDialog(QDialog):
    """Edita los datos de un producto (el stock no se cambia aquí)."""

    def __init__(self, producto, categorias, padre=None):
        super().__init__(padre)
        self.setWindowTitle("Editar producto")
        self.formulario = FormularioProducto(categorias, con_stock=False)
        self.formulario.cargar(producto)
        nota = QLabel(
            f"Stock actual: {producto['stock']} (el stock cambia con las entradas y las ventas)"
        )
        nota.setWordWrap(True)

        disposicion = QVBoxLayout(self)
        disposicion.addWidget(self.formulario)
        disposicion.addWidget(nota)
        disposicion.addWidget(_botones_dialogo(self, "Guardar cambios"))

    def datos(self):
        return self.formulario.datos()

    

class InventarioWidget(QWidget):
    COLUMNAS = [
        "Código", "Nombre", "Categoría", "Medida", "Stock",
        "Stock mín.", "P. compra", "P. venta",
    ]

    def __init__(self, usuario):
        super().__init__()
        self.usuario = usuario
        rol = usuario["rol"]
        self._productos = {}  # id -> producto (datos de la tabla actual)

        # ----- búsqueda -----
        self.txt_buscar = QLineEdit()
        self.txt_buscar.setPlaceholderText("Buscar por código o nombre...")
        self.txt_buscar.setClearButtonEnabled(True)
        fila_buscar = QHBoxLayout()
        fila_buscar.addWidget(QLabel("Buscar:"))
        fila_buscar.addWidget(self.txt_buscar, 1)

        self.lbl_bajo = QLabel("")
        self.lbl_bajo.setStyleSheet("font-weight: bold;")

        # ----- tabla -----
        self.tabla = QTableWidget(0, len(self.COLUMNAS))
        self.tabla.setHorizontalHeaderLabels(self.COLUMNAS)
        self.tabla.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tabla.verticalHeader().setVisible(False)
        encabezado = self.tabla.horizontalHeader()
        encabezado.setSectionResizeMode(QHeaderView.ResizeToContents)
        encabezado.setSectionResizeMode(1, QHeaderView.Stretch)
        encabezado.setSortIndicator(0, Qt.AscendingOrder)
        self.tabla.setSortingEnabled(True)

        # ----- acciones sobre el producto seleccionado -----
        self.btn_entrada = None
        self.btn_editar = None
        self.btn_eliminar = None
        fila_botones = QHBoxLayout()
        if tiene_permiso(rol, "registrar_entrada"):
            self.btn_entrada = QPushButton("Registrar entrada de stock")
            self.btn_entrada.clicked.connect(self._registrar_entrada)
            fila_botones.addWidget(self.btn_entrada)
            self.btn_historial = QPushButton("Historial de entradas")
            self.btn_historial.clicked.connect(self._ver_historial_entradas)
            fila_botones.addWidget(self.btn_historial)    
        if tiene_permiso(rol, "editar_eliminar_producto"):
            self.btn_editar = QPushButton("Editar producto")
            self.btn_editar.clicked.connect(self._editar_producto)
            self.btn_eliminar = QPushButton("Eliminar producto")
            self.btn_eliminar.clicked.connect(self._eliminar_producto)
            fila_botones.addWidget(self.btn_editar)
            fila_botones.addWidget(self.btn_eliminar)
        fila_botones.addStretch(1)

        self.lbl_estado = QLabel("")
        self.lbl_estado.setWordWrap(True)

        disposicion = QVBoxLayout(self)
        disposicion.addLayout(fila_buscar)
        disposicion.addWidget(self.lbl_bajo)
        disposicion.addWidget(self.tabla, 1)
        disposicion.addLayout(fila_botones)
        disposicion.addWidget(self.lbl_estado)

        # ----- registro de producto nuevo (debajo de la tabla) -----
        self.formulario = None
        if tiene_permiso(rol, "registrar_producto"):
            self.formulario = FormularioProducto(self._categorias(), con_stock=True, horizontal=True)
            self.btn_registrar = QPushButton("Registrar producto")
            self.btn_registrar.clicked.connect(self._registrar_producto)
            btn_limpiar = QPushButton("Limpiar")
            btn_limpiar.clicked.connect(self.formulario.limpiar)
            botones = QHBoxLayout()
            botones.addWidget(self.btn_registrar)
            botones.addWidget(btn_limpiar)
            botones.addStretch(1)
            caja = QVBoxLayout()
            caja.addWidget(self.formulario)
            caja.addLayout(botones)
            grupo = QGroupBox("Registrar producto nuevo")
            grupo.setLayout(caja)
            disposicion.addWidget(grupo)

        self.txt_buscar.textChanged.connect(self.cargar_productos)
        self.tabla.itemSelectionChanged.connect(self._actualizar_botones)
        self.cargar_productos()

    def showEvent(self, evento):
        super().showEvent(evento)
        self.cargar_productos()

    # ---------- utilidades ----------
    def _categorias(self):
        try:
            return inventario_service.listar_categorias(self.usuario)
        except ERRORES:
            return []

    def _mensaje(self, texto, error=False):
        self.lbl_estado.setStyleSheet("color: #b3261e;" if error else "color: #1b7f3b;")
        self.lbl_estado.setText(texto)

    def _confirmar(self, titulo, texto, texto_si):
        caja = QMessageBox(QMessageBox.Question, titulo, texto, parent=self)
        si = caja.addButton(texto_si, QMessageBox.YesRole)
        caja.addButton("Cancelar", QMessageBox.RejectRole)
        caja.exec()
        return caja.clickedButton() is si

    def _id_seleccionado(self):
        filas = self.tabla.selectionModel().selectedRows()
        if not filas:
            return None
        return self.tabla.item(filas[0].row(), 0).data(Qt.UserRole)

    def _producto_seleccionado(self):
        return self._productos.get(self._id_seleccionado())

    def _seleccionar(self, producto_id):
        for fila in range(self.tabla.rowCount()):
            if self.tabla.item(fila, 0).data(Qt.UserRole) == producto_id:
                self.tabla.selectRow(fila)
                return

    def _actualizar_botones(self):
        hay_seleccion = self._id_seleccionado() is not None
        for boton in (self.btn_entrada, self.btn_editar, self.btn_eliminar):
            if boton is not None:
                boton.setEnabled(hay_seleccion)

    # ---------- listado ----------
    def cargar_productos(self, *_):
        """Vuelve a leer la tabla (respeta la búsqueda y la selección)."""
        seleccionado = self._id_seleccionado()
        try:
            productos = inventario_service.listar_productos(self.usuario, self.txt_buscar.text())
        except ERRORES as error:
            self._mensaje(str(error), error=True)
            return

        self._productos = {p["id"]: p for p in productos}
        self.tabla.setSortingEnabled(False)
        self.tabla.setRowCount(len(productos))
        for fila, p in enumerate(productos):
            celdas = [
                QTableWidgetItem(p["codigo"]),
                QTableWidgetItem(p["nombre"]),
                QTableWidgetItem(p["categoria"] or ""),
                QTableWidgetItem(p["medida"] or ""),
                ItemNumerico(p["stock"], str(p["stock"])),
                ItemNumerico(p["stock_minimo"], str(p["stock_minimo"])),
                ItemNumerico(p["precio_compra"] or 0, f"{(p['precio_compra'] or 0):.2f}"),
                ItemNumerico(p["precio_venta"] or 0, f"{(p['precio_venta'] or 0):.2f}"),
            ]
            celdas[0].setData(Qt.UserRole, p["id"])
            for columna, celda in enumerate(celdas):
                if p["stock_bajo"]:
                    celda.setBackground(COLOR_STOCK_BAJO)
                    celda.setForeground(COLOR_TEXTO)
                    celda.setToolTip("Stock bajo: en el mínimo o por debajo")
                self.tabla.setItem(fila, columna, celda)
        self.tabla.setSortingEnabled(True)

        bajos = sum(1 for p in productos if p["stock_bajo"])
        if bajos:
            self.lbl_bajo.setStyleSheet("font-weight: bold; color: #b45309;")
            self.lbl_bajo.setText(f"Productos con stock bajo (resaltados): {bajos}")
        else:
            self.lbl_bajo.setStyleSheet("font-weight: bold;")
            self.lbl_bajo.setText("Sin productos con stock bajo.")
        if seleccionado is not None:
            self._seleccionar(seleccionado)
        self._actualizar_botones()

    # ---------- acciones ----------
    def _registrar_producto(self):
        try:
            inventario_service.registrar_producto(self.usuario, self.formulario.datos())
        except ERRORES as error:
            self._mensaje(str(error), error=True)
            return
        self._mensaje("Producto registrado correctamente.")
        self.formulario.limpiar()
        self.formulario.txt_codigo.setFocus()
        self.txt_buscar.clear()  # para que el producto nuevo se vea en la tabla
        self.cargar_productos()

    def _ver_historial_entradas(self):
        """Abre el historial; si hay un producto seleccionado, lo filtra por ese producto."""
        producto = self._producto_seleccionado()
        filtro = producto["codigo"] if producto else ""
        HistorialEntradasDialog(self.usuario, filtro, self).exec()

    def _registrar_entrada(self):
        producto = self._producto_seleccionado()
        if producto is None:
            return
        dialogo = EntradaDialog(producto, self)
        if dialogo.exec() != QDialog.Accepted:
            return
        try:
            nuevo = inventario_service.registrar_entrada(
                self.usuario, producto["id"], dialogo.cantidad(), dialogo.referencia()
            )
        except ERRORES as error:
            _aviso(self, QMessageBox.Warning, "No se pudo registrar la entrada", str(error))
            return
        self._mensaje(f"Entrada registrada. Nuevo stock de {producto['codigo']}: {nuevo}.")
        self.cargar_productos()

    def _editar_producto(self):
        producto = self._producto_seleccionado()
        if producto is None:
            return
        dialogo = EditarProductoDialog(producto, self._categorias(), self)
        while dialogo.exec() == QDialog.Accepted:
            try:
                inventario_service.editar_producto(self.usuario, producto["id"], dialogo.datos())
            except ERRORES as error:
                _aviso(self, QMessageBox.Warning, "No se pudo guardar", str(error))
                continue  # vuelve a abrir el diálogo con lo que escribió
            self._mensaje(f"Producto {producto['codigo']} actualizado.")
            self.cargar_productos()
            break

    def _eliminar_producto(self):
        producto = self._producto_seleccionado()
        if producto is None:
            return
        texto = (
            f"¿Eliminar «{producto['nombre']}» ({producto['codigo']})?\n\n"
            "Dejará de aparecer en el inventario y en las ventas, "
            "pero se conserva su historial."
        )
        if not self._confirmar("Eliminar producto", texto, "Sí, eliminar"):
            return
        try:
            inventario_service.eliminar_producto(self.usuario, producto["id"])
        except ERRORES as error:
            _aviso(self, QMessageBox.Warning, "No se pudo eliminar", str(error))
            return
        self._mensaje(f"Producto {producto['codigo']} eliminado.")
        self.cargar_productos()