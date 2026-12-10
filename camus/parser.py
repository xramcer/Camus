"""Análisis sintáctico de Camus (PLY / yacc).

La gramática está escrita en las funciones ``p_*`` (cada docstring es una
producción). El resultado es un AST (ver ``ast.py``).

Los errores sintácticos se acumulan en ``Gramatica.errores``. Para no detenerse
en el primero, la gramática tiene la regla de recuperación
``sentencia : error PUNTO_COMA``: tras un error se descartan tokens hasta el
siguiente ';' y el análisis continúa.
"""

import ply.yacc as yacc

from . import ast
from .errores import SINTACTICO, ErrorCamus, columna_de
from .lexer import INICIO_EXPRESION, INICIO_SENTENCIA, NOMBRES_TOKEN, OPERADORES, TOKENS_TIPO, crear_lexer, tokens  # noqa: F401  (PLY necesita `tokens`)


class _FuenteTokens:
    """Envuelve al lexer para recordar el último token entregado al parser."""

    def __init__(self, lexer):
        self.lexer = lexer
        self.anterior = None
        self.actual = None

    def input(self, texto):
        self.lexer.input(texto)

    def token(self):
        self.anterior = self.actual
        self.actual = self.lexer.token()
        return self.actual

    # PLY consulta estas posiciones al reducir producciones vacías (modo tracking)
    @property
    def lineno(self):
        return self.lexer.lineno

    @property
    def lexpos(self):
        return self.lexer.lexpos


class Gramatica:
    tokens = tokens

    # Precedencia de operadores, de menor a mayor
    precedence = (
        ("left", "O"),
        ("left", "Y"),
        ("right", "NO"),
        ("left", "IGUAL_IGUAL", "DIFERENTE"),
        ("left", "MENOR", "MAYOR", "MENOR_IGUAL", "MAYOR_IGUAL"),
        ("left", "MAS", "MENOS"),
        ("left", "POR", "DIV", "MOD"),
        ("right", "UMENOS"),
        ("right", "POT"),
    )

    def __init__(self, errorlog=None):
        self.errores = []
        self.codigo = ""
        self.fuente = None
        self.parser = yacc.yacc(
            module=self, start="programa", debug=False, write_tables=False,
            errorlog=errorlog or yacc.NullLogger(),
        )

    # ------------------------------------------------------------------ utilidades
    def _pos(self, p, n):
        """(línea, columna) del símbolo n de la producción."""
        return p.lineno(n), columna_de(self.codigo, p.lexpos(n))

    def _nodo(self, clase, p, n, *args, **kw):
        linea, col = self._pos(p, n)
        return clase(*args, linea=linea, col=col, **kw)

    def _acepta(self, token):
        """¿El parser aceptaría realmente `token` desde la pila actual?

        Las tablas LALR mezclan lookaheads de estados parecidos, así que la
        tabla sola puede listar tokens que en realidad fallarían después de
        reducir. Aquí se simulan las reducciones para quedarnos con los reales.
        """
        pila = list(self.parser.statestack)
        for _ in range(200):
            accion = self.parser.action.get(pila[-1], {}).get(token)
            if accion is None:
                return False
            if accion >= 0:
                return True            # desplazar (o aceptar)
            produccion = self.parser.productions[-accion]
            if produccion.len:
                del pila[-produccion.len:]
            destino = self.parser.goto.get(pila[-1], {}).get(produccion.name)
            if destino is None:
                return False
            pila.append(destino)
        return False

    def _esperados(self):
        """Tokens que el parser habría aceptado en el punto donde falló."""
        estado = self.parser.statestack[-1]
        candidatos = [t for t in self.parser.action.get(estado, {}) if t not in ("$end", "error")]
        return {t for t in candidatos if self._acepta(t)}

    @staticmethod
    def _describir(esperados):
        """Convierte el conjunto de tokens esperados en una frase corta."""
        esperados = set(esperados)
        partes = []
        if INICIO_EXPRESION <= esperados:
            esperados -= INICIO_EXPRESION
            esperados.discard("MENOS")        # el '-' unario también inicia una expresión
            partes.append("una expresión")
        if INICIO_SENTENCIA <= esperados:
            esperados -= INICIO_SENTENCIA
            partes.append("una instrucción")
        otros = esperados - OPERADORES
        if TOKENS_TIPO <= otros:
            otros -= TOKENS_TIPO
            partes.append("un tipo (entero, real, cadena o logico)")
        partes += sorted(NOMBRES_TOKEN.get(t, t) for t in otros)
        if esperados & OPERADORES:
            partes.append("un operador")
        return " o ".join(partes)

    # ------------------------------------------------------------------ programa
    def p_programa(self, p):
        """programa : sentencias
                    | empty"""
        p[0] = ast.Programa(p[1] or [], linea=1, col=1)

    def p_empty(self, p):
        "empty :"
        p[0] = None

    def p_sentencias_varias(self, p):
        "sentencias : sentencias sentencia"
        p[0] = p[1] + ([p[2]] if p[2] is not None else [])

    def p_sentencias_una(self, p):
        "sentencias : sentencia"
        p[0] = [p[1]] if p[1] is not None else []

    # ------------------------------------------------------------------ sentencias
    def p_sentencia_declaracion(self, p):
        "sentencia : declaracion PUNTO_COMA"
        p[0] = p[1]

    def p_sentencia_asignacion(self, p):
        "sentencia : asignacion PUNTO_COMA"
        p[0] = p[1]

    def p_sentencia_gritar(self, p):
        "sentencia : GRITAR PAR_IZQ expresion PAR_DER PUNTO_COMA"
        p[0] = self._nodo(ast.Gritar, p, 1, p[3])

    def p_sentencia_llamada(self, p):
        "sentencia : llamada PUNTO_COMA"
        p[0] = ast.SentenciaLlamada(p[1], linea=p[1].linea, col=p[1].col)

    def p_sentencia_rebelarse(self, p):
        "sentencia : REBELARSE PUNTO_COMA"
        p[0] = self._nodo(ast.Rebelarse, p, 1)

    def p_sentencia_persistir(self, p):
        "sentencia : PERSISTIR PUNTO_COMA"
        p[0] = self._nodo(ast.Persistir, p, 1)

    def p_sentencia_devolver(self, p):
        "sentencia : DEVOLVER expresion PUNTO_COMA"
        p[0] = self._nodo(ast.Devolver, p, 1, p[2])

    def p_sentencia_devolver_vacio(self, p):
        "sentencia : DEVOLVER PUNTO_COMA"
        p[0] = self._nodo(ast.Devolver, p, 1, None)

    def p_sentencia_estructura(self, p):
        """sentencia : condicional
                     | empujar
                     | ciclo
                     | accion"""
        p[0] = p[1]

    def p_sentencia_error(self, p):
        "sentencia : error PUNTO_COMA"
        p.parser.errok()     # ya re-sincronizamos: los errores siguientes vuelven a reportarse
        p[0] = None          # recuperación: se descarta hasta el ';'

    # ------------------------------------------------------------------ declaraciones
    def p_tipo(self, p):
        """tipo : T_ENTERO
                | T_REAL
                | T_CADENA
                | T_LOGICO"""
        p[0] = p[1]

    def p_declaracion_variable(self, p):
        "declaracion : SEA tipo ID"
        p[0] = self._nodo(ast.Declaracion, p, 1, p[2], p[3], None, False)

    def p_declaracion_variable_valor(self, p):
        "declaracion : SEA tipo ID IGUAL expresion"
        p[0] = self._nodo(ast.Declaracion, p, 1, p[2], p[3], p[5], False)

    def p_declaracion_constante(self, p):
        "declaracion : ROCA tipo ID IGUAL expresion"
        p[0] = self._nodo(ast.Declaracion, p, 1, p[2], p[3], p[5], True)

    def p_asignacion(self, p):
        """asignacion : ID IGUAL expresion
                      | ID MAS_IGUAL expresion
                      | ID MENOS_IGUAL expresion
                      | ID POR_IGUAL expresion
                      | ID DIV_IGUAL expresion"""
        p[0] = self._nodo(ast.Asignacion, p, 1, p[1], p[2], p[3])

    # ------------------------------------------------------------------ control de flujo
    def p_condicional(self, p):
        "condicional : ACASO expresion bloque"
        p[0] = self._nodo(ast.Condicional, p, 1, p[2], p[3], [])

    def p_condicional_contrario(self, p):
        "condicional : ACASO expresion bloque CONTRARIO bloque"
        p[0] = self._nodo(ast.Condicional, p, 1, p[2], p[3], p[5])

    def p_condicional_contrario_acaso(self, p):
        "condicional : ACASO expresion bloque CONTRARIO condicional"
        p[0] = self._nodo(ast.Condicional, p, 1, p[2], p[3], [p[5]])

    def p_empujar(self, p):
        "empujar : EMPUJAR expresion bloque"
        p[0] = self._nodo(ast.Empujar, p, 1, p[2], p[3])

    def p_ciclo(self, p):
        "ciclo : CICLO ID DESDE expresion HASTA expresion bloque"
        p[0] = self._nodo(ast.Ciclo, p, 1, p[2], p[4], p[6], None, p[7])

    def p_ciclo_paso(self, p):
        "ciclo : CICLO ID DESDE expresion HASTA expresion PASO expresion bloque"
        p[0] = self._nodo(ast.Ciclo, p, 1, p[2], p[4], p[6], p[8], p[9])

    def p_bloque(self, p):
        "bloque : LLAVE_IZQ sentencias LLAVE_DER"
        p[0] = p[2]

    def p_bloque_vacio(self, p):
        "bloque : LLAVE_IZQ LLAVE_DER"
        p[0] = []

    # ------------------------------------------------------------------ acciones (funciones)
    def p_accion(self, p):
        "accion : ACCION ID PAR_IZQ parametros PAR_DER bloque"
        p[0] = self._nodo(ast.Accion, p, 1, p[2], p[4], None, p[6])

    def p_accion_retorno(self, p):
        "accion : ACCION ID PAR_IZQ parametros PAR_DER FLECHA tipo bloque"
        p[0] = self._nodo(ast.Accion, p, 1, p[2], p[4], p[7], p[8])

    def p_parametros(self, p):
        """parametros : lista_parametros
                      | empty"""
        p[0] = p[1] or []

    def p_lista_parametros_uno(self, p):
        "lista_parametros : tipo ID"
        p[0] = [(p[1], p[2])]

    def p_lista_parametros_varios(self, p):
        "lista_parametros : lista_parametros COMA tipo ID"
        p[0] = p[1] + [(p[3], p[4])]

    # ------------------------------------------------------------------ expresiones
    def p_expresion_binaria(self, p):
        """expresion : expresion MAS expresion
                     | expresion MENOS expresion
                     | expresion POR expresion
                     | expresion DIV expresion
                     | expresion MOD expresion
                     | expresion POT expresion
                     | expresion IGUAL_IGUAL expresion
                     | expresion DIFERENTE expresion
                     | expresion MENOR expresion
                     | expresion MAYOR expresion
                     | expresion MENOR_IGUAL expresion
                     | expresion MAYOR_IGUAL expresion
                     | expresion Y expresion
                     | expresion O expresion"""
        # el nodo se ubica en el operador, que es donde suele estar el problema
        p[0] = self._nodo(ast.Binaria, p, 2, p[2], p[1], p[3])

    def p_expresion_menos_unario(self, p):
        "expresion : MENOS expresion %prec UMENOS"
        p[0] = self._nodo(ast.Unaria, p, 1, "-", p[2])

    def p_expresion_no(self, p):
        "expresion : NO expresion"
        p[0] = self._nodo(ast.Unaria, p, 1, "!", p[2])

    def p_expresion_grupo(self, p):
        "expresion : PAR_IZQ expresion PAR_DER"
        p[0] = p[2]

    def p_expresion_entero(self, p):
        "expresion : ENTERO"
        p[0] = self._nodo(ast.Literal, p, 1, p[1], "entero")

    def p_expresion_real(self, p):
        "expresion : REAL"
        p[0] = self._nodo(ast.Literal, p, 1, p[1], "real")

    def p_expresion_cadena(self, p):
        "expresion : CADENA"
        p[0] = self._nodo(ast.Literal, p, 1, p[1], "cadena")

    def p_expresion_logico(self, p):
        """expresion : CIERTO
                     | FALSO"""
        p[0] = self._nodo(ast.Literal, p, 1, p.slice[1].type == "CIERTO", "logico")

    def p_expresion_variable(self, p):
        "expresion : ID"
        p[0] = self._nodo(ast.Variable, p, 1, p[1])

    def p_expresion_llamada(self, p):
        "expresion : llamada"
        p[0] = p[1]

    def p_llamada(self, p):
        "llamada : ID PAR_IZQ argumentos PAR_DER"
        p[0] = self._nodo(ast.Llamada, p, 1, p[1], p[3])

    def p_argumentos(self, p):
        """argumentos : lista_argumentos
                      | empty"""
        p[0] = p[1] or []

    def p_lista_argumentos_uno(self, p):
        "lista_argumentos : expresion"
        p[0] = [p[1]]

    def p_lista_argumentos_varios(self, p):
        "lista_argumentos : lista_argumentos COMA expresion"
        p[0] = p[1] + [p[3]]

    # ------------------------------------------------------------------ errores
    def _fin_de_linea(self, linea):
        """Columna justo después del último carácter visible de la línea."""
        texto = self.codigo.split("\n")[linea - 1] if linea >= 1 else ""
        return len(texto.rstrip()) + 1

    def p_error(self, tok):
        esperados = self._esperados()

        if tok is None:
            lineas = self.codigo.rstrip().split("\n")
            linea = len(lineas)
            col = len(lineas[-1].rstrip()) + 1
            if "LLAVE_DER" in esperados:
                msg = "fin del archivo inesperado: falta cerrar un bloque con '}'"
            elif "PAR_DER" in esperados:
                msg = "fin del archivo inesperado: falta cerrar un paréntesis con ')'"
            elif "PUNTO_COMA" in esperados:
                msg = "fin del archivo inesperado: falta ';' al final de la instrucción"
            else:
                msg = "fin del archivo inesperado: la instrucción está incompleta"
            self.errores.append(ErrorCamus(SINTACTICO, msg, linea, col))
            return

        encontrado = NOMBRES_TOKEN.get(tok.type, tok.type)
        if tok.type in ("ENTERO", "REAL", "ID"):
            encontrado = f"{encontrado} '{tok.value}'"

        anterior = self.fuente.anterior if self.fuente else None
        if "PUNTO_COMA" in esperados:
            # lo más común: olvidaron el ';' al terminar una instrucción
            if anterior is not None and anterior.lineno < tok.lineno:
                linea, col = anterior.lineno, self._fin_de_linea(anterior.lineno)
            else:
                linea, col = tok.lineno, columna_de(self.codigo, tok.lexpos)
            msg = f"falta ';' antes de {encontrado}"
        else:
            linea, col = tok.lineno, columna_de(self.codigo, tok.lexpos)
            if esperados:
                msg = f"se encontró {encontrado} pero se esperaba {self._describir(esperados)}"
            else:
                msg = f"símbolo inesperado: {encontrado}"
        self.errores.append(ErrorCamus(SINTACTICO, msg, linea, col))

    # ------------------------------------------------------------------ API
    def analizar(self, codigo, lexer=None):
        """Devuelve ``(arbol, errores_sintacticos)``."""
        self.errores = []
        self.codigo = codigo
        lexer = lexer or crear_lexer()
        self.fuente = _FuenteTokens(lexer)
        arbol = self.parser.parse(codigo, lexer=self.fuente, tracking=True)
        return arbol, list(self.errores)


_gramatica = None


def obtener_gramatica():
    """La tabla LALR se construye una sola vez y se reutiliza."""
    global _gramatica
    if _gramatica is None:
        _gramatica = Gramatica()
    return _gramatica


def parsear(codigo, lexer=None):
    return obtener_gramatica().analizar(codigo, lexer)
