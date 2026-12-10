"""Editor de código de Camus: números de línea, resaltado de sintaxis,
sangría automática y marcado de líneas con error.

``EditorCodigo`` se usa en ``interfaz.ui`` como widget promovido de
``QPlainTextEdit`` (así lo hace también Qt Designer).
"""

import re

from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
    QTextFormat,
)
from PyQt6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from camus.lexer import RESERVADAS, TIPOS
from camus.semantico import PREDEFINIDAS

# ----------------------------------------------------------------------------
# Paleta (tema oscuro)
# ----------------------------------------------------------------------------
FONDO = "#1b1d23"
TEXTO = "#d7dae0"
GUTTER_FONDO = "#16181d"
GUTTER_TEXTO = "#5c6370"
LINEA_ACTUAL = "#23262e"
LINEA_ERROR = "#4a2326"

COLORES = {
    "palabra": "#e0a53a",      # palabras reservadas
    "tipo": "#56b6c2",         # tipos
    "constante": "#d19a66",    # cierto / falso
    "predefinida": "#61afef",  # raiz, longitud...
    "cadena": "#98c379",
    "numero": "#c678dd",
    "comentario": "#6b7280",
}

_LETRA = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ_"
PATRON = re.compile(
    rf"(?P<bloque>/\*.*?\*/)"
    rf"|(?P<abierto>/\*.*$)"
    rf"|(?P<linea>//.*$)"
    rf'|(?P<cadena>"(?:[^"\\]|\\.)*"?)'
    rf"|(?P<numero>\d+(?:\.\d+)?)"
    rf"|(?P<palabra>[{_LETRA}][{_LETRA}0-9]*)"
)

PALABRAS_CLAVE = {p for p in RESERVADAS if p not in TIPOS and p not in ("cierto", "falso")}


def _formato(color, negrita=False, cursiva=False):
    f = QTextCharFormat()
    f.setForeground(QColor(color))
    if negrita:
        f.setFontWeight(QFont.Weight.Bold)
    f.setFontItalic(cursiva)
    return f


class ResaltadorCamus(QSyntaxHighlighter):
    """Colorea palabras reservadas, tipos, cadenas, números y comentarios."""

    def __init__(self, documento):
        super().__init__(documento)
        self.f_palabra = _formato(COLORES["palabra"], negrita=True)
        self.f_tipo = _formato(COLORES["tipo"])
        self.f_constante = _formato(COLORES["constante"], negrita=True)
        self.f_predefinida = _formato(COLORES["predefinida"])
        self.f_cadena = _formato(COLORES["cadena"])
        self.f_numero = _formato(COLORES["numero"])
        self.f_comentario = _formato(COLORES["comentario"], cursiva=True)

    def highlightBlock(self, texto):
        # estado 1 = el bloque anterior terminó dentro de un comentario /* ... */
        self.setCurrentBlockState(0)
        inicio = 0
        if self.previousBlockState() == 1:
            fin = texto.find("*/")
            if fin == -1:
                self.setFormat(0, len(texto), self.f_comentario)
                self.setCurrentBlockState(1)
                return
            self.setFormat(0, fin + 2, self.f_comentario)
            inicio = fin + 2

        for m in PATRON.finditer(texto, inicio):
            tipo = m.lastgroup
            largo = m.end() - m.start()
            if tipo in ("bloque", "linea"):
                self.setFormat(m.start(), largo, self.f_comentario)
            elif tipo == "abierto":
                self.setFormat(m.start(), largo, self.f_comentario)
                self.setCurrentBlockState(1)
            elif tipo == "cadena":
                self.setFormat(m.start(), largo, self.f_cadena)
            elif tipo == "numero":
                self.setFormat(m.start(), largo, self.f_numero)
            else:
                palabra = m.group()
                if palabra in PALABRAS_CLAVE:
                    self.setFormat(m.start(), largo, self.f_palabra)
                elif palabra in TIPOS:
                    self.setFormat(m.start(), largo, self.f_tipo)
                elif palabra in ("cierto", "falso"):
                    self.setFormat(m.start(), largo, self.f_constante)
                elif palabra in PREDEFINIDAS:
                    self.setFormat(m.start(), largo, self.f_predefinida)


class _NumerosLinea(QWidget):
    """Margen izquierdo con los números de línea."""

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.ancho_numeros(), 0)

    def paintEvent(self, evento):
        self.editor.pintar_numeros(evento)


class EditorCodigo(QPlainTextEdit):
    SANGRIA = "    "

    def __init__(self, parent=None):
        super().__init__(parent)
        fuente = QFont("Consolas")
        fuente.setStyleHint(QFont.StyleHint.Monospace)
        fuente.setFixedPitch(True)
        fuente.setPointSize(12)
        self.setFont(fuente)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.setTabStopDistance(4 * self.fontMetrics().horizontalAdvance(" "))
        self.setStyleSheet(f"QPlainTextEdit {{ background: {FONDO}; color: {TEXTO}; border: none; "
                           f"selection-background-color: #3b4252; }}")

        self.lineas_con_error = set()
        self.resaltador = ResaltadorCamus(self.document())
        self._margen = _NumerosLinea(self)

        self.blockCountChanged.connect(self._actualizar_ancho_margen)
        self.updateRequest.connect(self._actualizar_margen)
        self.cursorPositionChanged.connect(self._actualizar_selecciones)
        self._actualizar_ancho_margen()
        self._actualizar_selecciones()

    # ------------------------------------------------------------------ números de línea
    def ancho_numeros(self):
        digitos = max(3, len(str(max(1, self.blockCount()))))
        return 14 + self.fontMetrics().horizontalAdvance("9") * digitos

    def _actualizar_ancho_margen(self, _=0):
        self.setViewportMargins(self.ancho_numeros(), 0, 0, 0)

    def _actualizar_margen(self, rect, dy):
        if dy:
            self._margen.scroll(0, dy)
        else:
            self._margen.update(0, rect.y(), self._margen.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._actualizar_ancho_margen()

    def resizeEvent(self, evento):
        super().resizeEvent(evento)
        area = self.contentsRect()
        self._margen.setGeometry(QRect(area.left(), area.top(), self.ancho_numeros(), area.height()))

    def pintar_numeros(self, evento):
        pintor = QPainter(self._margen)
        pintor.fillRect(evento.rect(), QColor(GUTTER_FONDO))
        bloque = self.firstVisibleBlock()
        numero = bloque.blockNumber()
        arriba = round(self.blockBoundingGeometry(bloque).translated(self.contentOffset()).top())
        abajo = arriba + round(self.blockBoundingRect(bloque).height())
        metricas = self.fontMetrics()

        while bloque.isValid() and arriba <= evento.rect().bottom():
            if bloque.isVisible() and abajo >= evento.rect().top():
                texto = str(numero + 1)
                con_error = (numero + 1) in self.lineas_con_error
                pintor.setPen(QColor("#e06c75" if con_error else GUTTER_TEXTO))
                x = self._margen.width() - metricas.horizontalAdvance(texto) - 8
                pintor.drawText(x, arriba + metricas.ascent(), texto)
            bloque = bloque.next()
            arriba = abajo
            abajo = arriba + round(self.blockBoundingRect(bloque).height())
            numero += 1
        pintor.end()

    # ------------------------------------------------------------------ líneas resaltadas
    def marcar_errores(self, lineas):
        """Resalta las líneas con error (lista de números de línea, base 1)."""
        self.lineas_con_error = set(lineas)
        self._actualizar_selecciones()
        self._margen.update()

    def limpiar_errores(self):
        self.marcar_errores([])

    def _actualizar_selecciones(self):
        selecciones = []
        for linea in sorted(self.lineas_con_error):
            bloque = self.document().findBlockByNumber(linea - 1)
            if not bloque.isValid():
                continue
            s = QTextEdit.ExtraSelection()
            s.format.setBackground(QColor(LINEA_ERROR))
            s.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
            s.cursor = QTextCursor(bloque)
            s.cursor.clearSelection()
            selecciones.append(s)

        actual = QTextEdit.ExtraSelection()
        actual.format.setBackground(QColor(LINEA_ACTUAL))
        actual.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        actual.cursor = self.textCursor()
        actual.cursor.clearSelection()
        selecciones.insert(0, actual)
        self.setExtraSelections(selecciones)

    def ir_a(self, linea, columna=1):
        """Lleva el cursor a (línea, columna), ambas base 1."""
        bloque = self.document().findBlockByNumber(max(0, linea - 1))
        if not bloque.isValid():
            return
        cursor = QTextCursor(bloque)
        cursor.movePosition(QTextCursor.MoveOperation.Right, QTextCursor.MoveMode.MoveAnchor,
                            min(max(0, (columna or 1) - 1), max(0, bloque.length() - 1)))
        self.setTextCursor(cursor)
        self.centerCursor()
        self.setFocus()

    # ------------------------------------------------------------------ teclado
    def keyPressEvent(self, evento):
        tecla = evento.key()
        if tecla == Qt.Key.Key_Tab and not evento.modifiers():
            self.insertPlainText(self.SANGRIA)
            return
        if tecla in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not evento.modifiers():
            self._nueva_linea_con_sangria()
            return
        super().keyPressEvent(evento)

    def _nueva_linea_con_sangria(self):
        cursor = self.textCursor()
        linea = cursor.block().text()
        antes = linea[: cursor.positionInBlock()]
        despues = linea[cursor.positionInBlock():]
        sangria = antes[: len(antes) - len(antes.lstrip(" \t"))]
        if antes.rstrip().endswith("{"):
            if despues.lstrip().startswith("}"):
                # { | }  ->  deja el '}' en su propia línea
                cursor.insertText("\n" + sangria + self.SANGRIA + "\n" + sangria)
                cursor.movePosition(QTextCursor.MoveOperation.Up)
                cursor.movePosition(QTextCursor.MoveOperation.EndOfLine)
                self.setTextCursor(cursor)
                return
            sangria += self.SANGRIA
        cursor.insertText("\n" + sangria)
        self.setTextCursor(cursor)
