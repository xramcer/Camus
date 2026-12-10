"""Ventana principal del IDE de Camus.

La interfaz se diseñó en Qt Designer (``interfaz.ui``) y aquí solo se carga y
se le conecta la lógica: archivos, edición, búsqueda y análisis del código.
"""

import os

from PyQt6 import uic
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QFont, QTextCursor, QTextDocument
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QTableWidgetItem,
)

from camus import compilador
from camus.ast import a_texto

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_UI = os.path.join(RAIZ, "ide", "interfaz.ui")
CARPETA_EJEMPLOS = os.path.join(RAIZ, "ejemplos")
FILTRO_ARCHIVOS = "Programas Camus (*.cam);;Todos los archivos (*)"
MAX_TOKENS_MOSTRADOS = 5000

VERDE = "#98c379"
ROJO = "#e06c75"
AMBAR = "#e0a53a"

ESTILO = """
QMainWindow, QWidget#centralwidget { background: #1b1d23; }
QWidget { color: #d7dae0; font-size: 13px; }
QMenuBar { background: #16181d; color: #d7dae0; }
QMenuBar::item { padding: 5px 10px; background: transparent; }
QMenuBar::item:selected { background: #2c313c; }
QMenu { background: #1f2229; color: #d7dae0; border: 1px solid #333844; }
QMenu::item { padding: 5px 26px 5px 20px; }
QMenu::item:selected { background: #e0a53a; color: #16181d; }
QMenu::item:disabled { color: #5c6370; }
QMenu::separator { height: 1px; background: #333844; margin: 4px 8px; }
QToolBar { background: #16181d; border: none; border-bottom: 1px solid #2c313c; padding: 3px; spacing: 4px; }
QToolButton { background: transparent; color: #d7dae0; padding: 5px 12px; border: 1px solid transparent; border-radius: 4px; }
QToolButton:hover { background: #2c313c; border-color: #3b4252; }
QToolButton:pressed { background: #3b4252; }
QToolButton:disabled { color: #5c6370; }
QStatusBar { background: #16181d; color: #9aa0ab; border-top: 1px solid #2c313c; }
QSplitter::handle { background: #2c313c; height: 3px; }
QTabWidget::pane { border: none; border-top: 1px solid #2c313c; background: #1b1d23; }
QTabBar::tab { background: #16181d; color: #9aa0ab; padding: 6px 16px; border: none; }
QTabBar::tab:selected { color: #e0a53a; border-bottom: 2px solid #e0a53a; background: #1b1d23; }
QTabBar::tab:hover:!selected { color: #d7dae0; }
QPlainTextEdit#consola, QPlainTextEdit#textoArbol { background: #14161a; color: #d7dae0; border: none; }
QTableWidget { background: #14161a; alternate-background-color: #181b20; gridline-color: #23262e; border: none; }
QTableWidget::item:selected { background: #3b4252; color: #ffffff; }
QHeaderView::section { background: #1f2229; color: #9aa0ab; padding: 4px 8px; border: none; border-right: 1px solid #2c313c; }
QWidget#barraBusqueda { background: #1f2229; border-bottom: 1px solid #2c313c; }
QLineEdit { background: #14161a; color: #d7dae0; border: 1px solid #333844; border-radius: 4px; padding: 4px 8px; }
QLineEdit:focus { border-color: #e0a53a; }
QPushButton { background: #2c313c; color: #d7dae0; border: 1px solid #3b4252; border-radius: 4px; padding: 4px 12px; }
QPushButton:hover { background: #3b4252; }
QCheckBox { spacing: 6px; }
QScrollBar:vertical { background: #16181d; width: 12px; }
QScrollBar::handle:vertical { background: #3b4252; border-radius: 5px; min-height: 24px; }
QScrollBar:horizontal { background: #16181d; height: 12px; }
QScrollBar::handle:horizontal { background: #3b4252; border-radius: 5px; min-width: 24px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
"""


def _fuente_monoespaciada(tamano=11):
    fuente = QFont("Consolas")
    fuente.setStyleHint(QFont.StyleHint.Monospace)
    fuente.setFixedPitch(True)
    fuente.setPointSize(tamano)
    return fuente


class VentanaCamus(QMainWindow):
    def __init__(self):
        super().__init__()
        uic.loadUi(RUTA_UI, self)       # crea todos los widgets y acciones definidos en Qt Designer
        self.setStyleSheet(ESTILO)

        self.ruta_actual = None
        self.nombre_documento = "sin_titulo.cam"
        self._errores = []

        self._configurar_tablas()
        self._configurar_barra_estado()
        self._conectar_acciones()
        self._cargar_ejemplos()

        self.consola.setFont(_fuente_monoespaciada())
        self.textoArbol.setFont(_fuente_monoespaciada(10))
        self.textoArbol.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.divisor.setSizes([520, 240])

        self.editor.document().modificationChanged.connect(self._actualizar_titulo)
        self._actualizar_titulo()
        self._cargar_programa_inicial()
        self.editor.setFocus()

    # ================================================================== preparación
    def _configurar_tablas(self):
        columnas = {
            self.tablaErrores: ["Fase", "Línea", "Columna", "Mensaje"],
            self.tablaTokens: ["Línea", "Columna", "Token", "Valor"],
            self.tablaSimbolos: ["Nombre", "Categoría", "Tipo", "Ámbito", "Línea"],
        }
        for tabla, titulos in columnas.items():
            tabla.setColumnCount(len(titulos))
            tabla.setHorizontalHeaderLabels(titulos)
            tabla.verticalHeader().setVisible(False)
            tabla.setAlternatingRowColors(True)
            tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
            tabla.horizontalHeader().setStretchLastSection(True)
            tabla.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self.tablaErrores.setColumnWidth(0, 100)
        self.tablaErrores.setColumnWidth(1, 70)
        self.tablaErrores.setColumnWidth(2, 80)
        self.tablaErrores.cellDoubleClicked.connect(self._ir_al_error)
        self.tablaTokens.setColumnWidth(2, 150)
        self.tablaSimbolos.setColumnWidth(0, 160)
        self.tablaSimbolos.setColumnWidth(1, 110)
        self.tablaSimbolos.setColumnWidth(2, 220)
        self.tablaSimbolos.setColumnWidth(3, 160)

    def _configurar_barra_estado(self):
        self.etiquetaResultado = QLabel("Listo")
        self.etiquetaCursor = QLabel("Ln 1, Col 1")
        self.barraEstado.addWidget(self.etiquetaResultado)
        self.barraEstado.addPermanentWidget(self.etiquetaCursor)
        self.editor.cursorPositionChanged.connect(self._actualizar_cursor)

    def _conectar_acciones(self):
        # Archivo
        self.actionNuevo.triggered.connect(self.nuevo)
        self.actionAbrir.triggered.connect(self.abrir)
        self.actionGuardar.triggered.connect(self.guardar)
        self.actionGuardarComo.triggered.connect(self.guardar_como)
        self.actionSalir.triggered.connect(self.close)
        # Edición (el editor ya implementa copiar, pegar, etc.)
        self.actionDeshacer.triggered.connect(self.editor.undo)
        self.actionRehacer.triggered.connect(self.editor.redo)
        self.actionCortar.triggered.connect(self.editor.cut)
        self.actionCopiar.triggered.connect(self.editor.copy)
        self.actionPegar.triggered.connect(self.editor.paste)
        self.actionSeleccionarTodo.triggered.connect(self.editor.selectAll)
        for accion in (self.actionDeshacer, self.actionRehacer, self.actionCortar, self.actionCopiar):
            accion.setEnabled(False)
        self.editor.undoAvailable.connect(self.actionDeshacer.setEnabled)
        self.editor.redoAvailable.connect(self.actionRehacer.setEnabled)
        self.editor.copyAvailable.connect(self.actionCopiar.setEnabled)
        self.editor.copyAvailable.connect(self.actionCortar.setEnabled)
        # Búsqueda
        self.actionBuscar.triggered.connect(self.mostrar_busqueda)
        self.actionBuscarSiguiente.triggered.connect(self.buscar_siguiente)
        self.actionBuscarAnterior.triggered.connect(self.buscar_anterior)
        self.botonSiguiente.clicked.connect(self.buscar_siguiente)
        self.botonAnterior.clicked.connect(self.buscar_anterior)
        self.botonCerrarBusqueda.clicked.connect(self.cerrar_busqueda)
        self.campoBuscar.returnPressed.connect(self.buscar_siguiente)
        self.campoBuscar.textChanged.connect(self._actualizar_coincidencias)
        self.casillaMayusculas.toggled.connect(self._actualizar_coincidencias)
        # Compilador
        self.actionAnalizar.triggered.connect(self.analizar)
        self.actionEjecutar.triggered.connect(self.ejecutar)
        self.actionLimpiarConsola.triggered.connect(self.consola.clear)
        self.actionAcercaDe.triggered.connect(self.acerca_de)

    def _cargar_ejemplos(self):
        self.menuEjemplos.clear()
        if not os.path.isdir(CARPETA_EJEMPLOS):
            self.menuEjemplos.setEnabled(False)
            return
        for nombre in sorted(os.listdir(CARPETA_EJEMPLOS)):
            if nombre.endswith(".cam"):
                accion = QAction(nombre, self)
                ruta = os.path.join(CARPETA_EJEMPLOS, nombre)
                accion.triggered.connect(lambda _checked=False, r=ruta: self._abrir_ejemplo(r))
                self.menuEjemplos.addAction(accion)

    def _cargar_programa_inicial(self):
        ruta = os.path.join(CARPETA_EJEMPLOS, "hola.cam")
        if os.path.isfile(ruta):
            self.editor.setPlainText(self._leer(ruta))
            self.editor.document().setModified(False)

    # ================================================================== archivos
    @staticmethod
    def _leer(ruta):
        with open(ruta, encoding="utf-8", errors="replace") as f:
            return f.read()

    def _actualizar_titulo(self, *_):
        marca = " •" if self.editor.document().isModified() else ""
        self.setWindowTitle(f"{self.nombre_documento}{marca} — Camus")

    def _limpiar_resultados(self):
        self.consola.clear()
        self.textoArbol.clear()
        for tabla in (self.tablaErrores, self.tablaTokens, self.tablaSimbolos):
            tabla.setRowCount(0)
        self._errores = []
        self.editor.limpiar_errores()
        self.etiquetaResultado.setText("Listo")
        self.etiquetaResultado.setStyleSheet("")

    def _confirmar_descarte(self):
        """Pregunta qué hacer con los cambios sin guardar. Devuelve False si se cancela."""
        if not self.editor.document().isModified():
            return True
        boton = QMessageBox.question(
            self, "Camus", "El programa tiene cambios sin guardar. ¿Quieres guardarlos?",
            QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if boton == QMessageBox.StandardButton.Save:
            return self.guardar()
        return boton == QMessageBox.StandardButton.Discard

    def nuevo(self):
        if not self._confirmar_descarte():
            return
        self.editor.clear()
        self.editor.document().setModified(False)
        self.ruta_actual = None
        self.nombre_documento = "sin_titulo.cam"
        self._limpiar_resultados()
        self._actualizar_titulo()

    def abrir(self):
        if not self._confirmar_descarte():
            return
        carpeta = os.path.dirname(self.ruta_actual) if self.ruta_actual else CARPETA_EJEMPLOS
        ruta, _ = QFileDialog.getOpenFileName(self, "Abrir programa", carpeta, FILTRO_ARCHIVOS)
        if ruta:
            self._cargar(ruta)

    def _cargar(self, ruta):
        try:
            texto = self._leer(ruta)
        except OSError as e:
            QMessageBox.critical(self, "Camus", f"No se pudo abrir el archivo:\n{e}")
            return
        self.editor.setPlainText(texto)
        self.editor.document().setModified(False)
        self.ruta_actual = ruta
        self.nombre_documento = os.path.basename(ruta)
        self._limpiar_resultados()
        self._actualizar_titulo()

    def _abrir_ejemplo(self, ruta):
        if not self._confirmar_descarte():
            return
        self._cargar(ruta)
        # los ejemplos se abren como copia: "Guardar" pedirá un nombre nuevo
        self.ruta_actual = None
        self.nombre_documento = os.path.basename(ruta) + " (ejemplo)"
        self._actualizar_titulo()

    def guardar(self):
        if not self.ruta_actual:
            return self.guardar_como()
        return self._escribir(self.ruta_actual)

    def guardar_como(self):
        carpeta = os.path.dirname(self.ruta_actual) if self.ruta_actual else RAIZ
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar programa", carpeta, FILTRO_ARCHIVOS)
        if not ruta:
            return False
        if not os.path.splitext(ruta)[1]:
            ruta += ".cam"
        return self._escribir(ruta)

    def _escribir(self, ruta):
        try:
            with open(ruta, "w", encoding="utf-8", newline="\n") as f:
                f.write(self.editor.toPlainText())
        except OSError as e:
            QMessageBox.critical(self, "Camus", f"No se pudo guardar el archivo:\n{e}")
            return False
        self.ruta_actual = ruta
        self.nombre_documento = os.path.basename(ruta)
        self.editor.document().setModified(False)
        self._actualizar_titulo()
        self.barraEstado.showMessage(f"Guardado en {ruta}", 4000)
        return True

    def closeEvent(self, evento):
        if self._confirmar_descarte():
            evento.accept()
        else:
            evento.ignore()

    # ================================================================== búsqueda
    def mostrar_busqueda(self):
        self.barraBusqueda.setVisible(True)
        seleccion = self.editor.textCursor().selectedText()
        if seleccion and "\u2029" not in seleccion:       # \u2029 = salto de línea en Qt
            self.campoBuscar.setText(seleccion)
        self.campoBuscar.setFocus()
        self.campoBuscar.selectAll()
        self._actualizar_coincidencias()

    def cerrar_busqueda(self):
        self.barraBusqueda.setVisible(False)
        self.editor.setFocus()

    def keyPressEvent(self, evento):
        if evento.key() == Qt.Key.Key_Escape and self.barraBusqueda.isVisible():
            self.cerrar_busqueda()
            return
        super().keyPressEvent(evento)

    def _actualizar_coincidencias(self, *_):
        texto = self.campoBuscar.text()
        if not texto:
            self.etiquetaCoincidencias.setText("")
            return
        contenido = self.editor.toPlainText()
        if self.casillaMayusculas.isChecked():
            total = contenido.count(texto)
        else:
            total = contenido.lower().count(texto.lower())
        self.etiquetaCoincidencias.setText(
            "Sin coincidencias" if total == 0 else f"{total} coincidencia{'s' if total != 1 else ''}"
        )

    def _buscar(self, atras):
        texto = self.campoBuscar.text()
        if not texto:
            return
        distinguir = self.casillaMayusculas.isChecked()
        flag_atras = QTextDocument.FindFlag.FindBackward
        flag_mayus = QTextDocument.FindFlag.FindCaseSensitively

        def intentar():
            if atras and distinguir:
                return self.editor.find(texto, flag_atras | flag_mayus)
            if atras:
                return self.editor.find(texto, flag_atras)
            if distinguir:
                return self.editor.find(texto, flag_mayus)
            return self.editor.find(texto)

        if intentar():
            return
        # al llegar al final (o al principio) se continúa desde el otro extremo
        cursor = self.editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End if atras else QTextCursor.MoveOperation.Start)
        self.editor.setTextCursor(cursor)
        if not intentar():
            self.barraEstado.showMessage(f"No se encontró «{texto}»", 3000)

    def buscar_siguiente(self):
        if not self.barraBusqueda.isVisible():
            self.mostrar_busqueda()
            return
        self._buscar(atras=False)

    def buscar_anterior(self):
        if not self.barraBusqueda.isVisible():
            self.mostrar_busqueda()
            return
        self._buscar(atras=True)

    # ================================================================== compilador
    def analizar(self):
        self._procesar(ejecutar=False)

    def ejecutar(self):
        self._procesar(ejecutar=True)

    def _procesar(self, ejecutar):
        codigo = self.editor.toPlainText()
        try:
            resultado = compilador.ejecutar(codigo) if ejecutar else compilador.analizar(codigo)
        except Exception as e:      # un fallo interno no debe cerrar el IDE
            QMessageBox.critical(self, "Camus", f"Error interno del compilador:\n{type(e).__name__}: {e}")
            return
        self._mostrar(resultado, ejecutar)

    def _mostrar(self, resultado, se_ejecuto):
        self._errores = resultado.errores
        self._llenar_errores(resultado.errores)
        self._llenar_tokens(resultado.tokens)
        self._llenar_simbolos(resultado.simbolos)
        self.textoArbol.setPlainText(
            a_texto(resultado.arbol) if resultado.arbol is not None
            else "(No hay árbol: el código tiene errores léxicos o sintácticos.)"
        )
        self.editor.marcar_errores([e.linea for e in resultado.errores if e.linea])

        # --- consola
        lineas = []
        if resultado.ejecutado:
            lineas += resultado.salida
            lineas.append("")
        if resultado.errores:
            n = len(resultado.errores)
            lineas.append(f"✖ {n} error{'es' if n != 1 else ''}:")
            lineas += [f"  • {e}" for e in resultado.errores]
        elif resultado.ejecutado:
            lineas.append("✔ Ejecución terminada.")
        else:
            lineas.append("✔ Código válido: sin errores léxicos, sintácticos ni semánticos.")
        self.consola.setPlainText("\n".join(lineas))

        # --- estado y pestaña visible
        if resultado.errores:
            n = len(resultado.errores)
            fase = resultado.errores[0].fase.lower()
            self._estado(f"✖ {n} error{'es' if n != 1 else ''} ({fase})", ROJO)
            self.pestanas.setCurrentWidget(self.pestanaErrores)
        else:
            self._estado("✔ Código válido" + (" · ejecutado" if se_ejecuto else ""), VERDE)
            self.pestanas.setCurrentWidget(self.pestanaConsola)

    def _estado(self, texto, color):
        self.etiquetaResultado.setText(texto)
        self.etiquetaResultado.setStyleSheet(f"color: {color}; font-weight: bold;")

    @staticmethod
    def _celda(texto, alinear_centro=False):
        item = QTableWidgetItem(str(texto))
        if alinear_centro:
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        return item

    def _llenar_errores(self, errores):
        tabla = self.tablaErrores
        tabla.setRowCount(len(errores))
        for fila, e in enumerate(errores):
            tabla.setItem(fila, 0, self._celda(e.fase))
            tabla.setItem(fila, 1, self._celda("" if e.linea is None else e.linea, True))
            tabla.setItem(fila, 2, self._celda("" if e.columna is None else e.columna, True))
            tabla.setItem(fila, 3, self._celda(e.mensaje))

    def _llenar_tokens(self, tokens):
        tabla = self.tablaTokens
        mostrados = tokens[:MAX_TOKENS_MOSTRADOS]
        tabla.setRowCount(len(mostrados))
        for fila, (tipo, valor, linea, columna) in enumerate(mostrados):
            tabla.setItem(fila, 0, self._celda(linea, True))
            tabla.setItem(fila, 1, self._celda(columna, True))
            tabla.setItem(fila, 2, self._celda(tipo))
            tabla.setItem(fila, 3, self._celda(repr(valor) if tipo == "CADENA" else valor))

    def _llenar_simbolos(self, simbolos):
        tabla = self.tablaSimbolos
        tabla.setRowCount(len(simbolos))
        for fila, s in enumerate(simbolos):
            tipo = s.tipo
            if s.categoria == "accion":
                retorno = "—" if s.tipo == "nada" else s.tipo
                tipo = f"({', '.join(s.parametros or [])}) → {retorno}"
            tabla.setItem(fila, 0, self._celda(s.nombre))
            tabla.setItem(fila, 1, self._celda(s.categoria))
            tabla.setItem(fila, 2, self._celda(tipo))
            tabla.setItem(fila, 3, self._celda(s.ambito))
            tabla.setItem(fila, 4, self._celda(s.linea, True))

    def _ir_al_error(self, fila, _columna):
        if 0 <= fila < len(self._errores):
            e = self._errores[fila]
            if e.linea:
                self.editor.ir_a(e.linea, e.columna or 1)

    # ================================================================== varios
    def _actualizar_cursor(self):
        cursor = self.editor.textCursor()
        self.etiquetaCursor.setText(f"Ln {cursor.blockNumber() + 1}, Col {cursor.positionInBlock() + 1}")

    def acerca_de(self):
        QMessageBox.about(
            self, "Acerca de Camus",
            "<h3>Camus</h3>"
            "<p>Un lenguaje de programación con editor y compilador propios.</p>"
            "<p>Análisis léxico y sintáctico con <b>PLY</b>, interfaz con <b>PyQt6</b>.</p>"
            "<p><i>«Hay que imaginar a Sísifo feliz.»</i></p>",
        )
