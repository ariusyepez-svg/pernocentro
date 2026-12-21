"""Boleta virtual: vista previa de la venta, con opción de guardar en PDF o imprimir."""
from datetime import datetime
from html import escape

from PySide6.QtGui import QPageSize
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtWidgets import (
    QDialog, QFileDialog, QHBoxLayout, QMessageBox, QPushButton,
    QTextBrowser, QVBoxLayout,
)

NEGOCIO = "PERNOCENTRO ENMANUEL"


def numero_boleta(venta_id):
    return f"B001-{int(venta_id):06d}"


def fecha_hora(texto):
    """'2026-12-20 15:30:05' -> ('20/12/2026', '15:30:05')."""
    try:
        f = datetime.strptime(texto, "%Y-%m-%d %H:%M:%S")
        return f.strftime("%d/%m/%Y"), f.strftime("%H:%M:%S")
    except (ValueError, TypeError):
        return str(texto), ""


def construir_html(boleta, cliente):
    """Arma el texto de la boleta en HTML simple."""
    fecha, hora = fecha_hora(boleta["fecha"])
    # cliente=None: no se muestra la línea (boleta reimpresa desde el historial)
    linea_cliente = ""
    if cliente is not None:
        linea_cliente = f"<b>Cliente:</b> {escape(cliente.strip() or 'Cliente varios')}<br>"
    vendedor = boleta.get("nombre_completo") or boleta.get("nombre_usuario") or ""

    filas = ""
    for it in boleta["items"]:
        nombre = escape(it["nombre"])
        if it.get("medida"):
            nombre += f" ({escape(it['medida'])})"
        filas += (
            "<tr>"
            f"<td>{it['cantidad']}</td>"
            f"<td>{escape(it['codigo'])} - {nombre}</td>"
            f"<td align='right'>{it['precio_unitario']:.2f}</td>"
            f"<td align='right'>{it['subtotal']:.2f}</td>"
            "</tr>"
        )

    return f"""
    <div style="font-family: Arial;">
      <h2 align="center">{NEGOCIO}</h2>
      <h3 align="center">BOLETA DE VENTA<br>N.º {numero_boleta(boleta['id'])}</h3>
      <p>
        <b>Fecha:</b> {fecha} &nbsp;&nbsp; <b>Hora:</b> {hora}<br>
        {linea_cliente}
        <b>Vendedor:</b> {escape(vendedor)}
      </p>
      <table width="100%" border="1" cellspacing="0" cellpadding="4">
        <tr bgcolor="#dddddd">
          <th>Cant.</th><th>Descripción</th><th>P. unit. (S/)</th><th>Importe (S/)</th>
        </tr>
        {filas}
      </table>
      <h3 align="right">TOTAL: S/ {boleta['total']:.2f}</h3>
      <p align="center">¡Gracias por su compra!</p>
    </div>
    """


class BoletaDialog(QDialog):
    def __init__(self, boleta, cliente, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Boleta {numero_boleta(boleta['id'])}")
        self.resize(560, 620)
        self.numero = numero_boleta(boleta["id"])

        self.vista = QTextBrowser()
        self.vista.setHtml(construir_html(boleta, cliente))

        btn_pdf = QPushButton("Guardar PDF")
        btn_pdf.clicked.connect(self.guardar_pdf)
        btn_imprimir = QPushButton("Imprimir")
        btn_imprimir.clicked.connect(self.imprimir)
        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.clicked.connect(self.accept)
        btn_cerrar.setDefault(True)

        botones = QHBoxLayout()
        botones.addStretch(1)
        botones.addWidget(btn_pdf)
        botones.addWidget(btn_imprimir)
        botones.addWidget(btn_cerrar)

        capa = QVBoxLayout(self)
        capa.addWidget(self.vista)
        capa.addLayout(botones)

    def guardar_pdf(self):
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar boleta", f"boleta_{self.numero}.pdf", "PDF (*.pdf)"
        )
        if not ruta:
            return
        impresora = QPrinter(QPrinter.PrinterMode.HighResolution)
        impresora.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        impresora.setPageSize(QPageSize(QPageSize.PageSizeId.A5))
        impresora.setOutputFileName(ruta)
        self.vista.document().print_(impresora)
        QMessageBox.information(self, "Boleta", f"PDF guardado en:\n{ruta}")

    def imprimir(self):
        impresora = QPrinter(QPrinter.PrinterMode.HighResolution)
        dialogo = QPrintDialog(impresora, self)
        if dialogo.exec() == QDialog.DialogCode.Accepted:
            self.vista.document().print_(impresora)