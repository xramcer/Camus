"""Análisis semántico de Camus.

Recorre el AST comprobando lo que la gramática no puede garantizar:
declaraciones, ámbitos, tipos, constantes, acciones (funciones) y uso correcto
de ``rebelarse`` / ``persistir`` / ``devolver``.

Tipos del lenguaje: entero, real, cadena, logico. Internamente también existe
``nada`` (una acción sin valor de retorno) y ``error`` (ya se reportó un
problema; sirve para no encadenar errores en cascada).
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

from . import ast
from .errores import SEMANTICO, ErrorCamus

NADA = "nada"
ERROR = "error"
NUMERICOS = ("entero", "real")

# Acciones predefinidas: nombre -> (tipos de parámetros, tipo de retorno)
# 'numero' = entero o real, 'cualquiera' = cualquier tipo con valor,
# retorno 'mismo' = el mismo tipo que el argumento.
PREDEFINIDAS = {
    "raiz": (["numero"], "real"),
    "absoluto": (["numero"], "mismo"),
    "longitud": (["cadena"], "entero"),
    "aCadena": (["cualquiera"], "cadena"),
    "aEntero": (["cualquiera"], "entero"),
    "aReal": (["cualquiera"], "real"),
}


@dataclass
class Simbolo:
    nombre: str
    categoria: str          # variable | constante | parametro | accion | ciclo
    tipo: str
    ambito: str
    linea: int
    columna: int
    parametros: Optional[List[str]] = None


class AnalizadorSemantico:
    def __init__(self):
        self.errores: List[ErrorCamus] = []
        self.simbolos: List[Simbolo] = []       # para mostrar la tabla de símbolos
        self._ambitos: List[Dict[str, Simbolo]] = []
        self._accion_actual: Optional[ast.Accion] = None
        self._profundidad_ciclos = 0
        self._nivel_bloque = 0

    # ------------------------------------------------------------------ utilidades
    def _error(self, mensaje, nodo):
        self.errores.append(ErrorCamus(SEMANTICO, mensaje, nodo.linea, nodo.col))

    def _etiqueta_ambito(self):
        base = self._accion_actual.nombre if self._accion_actual else "global"
        return base if self._nivel_bloque == 0 else f"{base} (bloque)"

    def _declarar(self, nombre, categoria, tipo, nodo, parametros=None, registrar=True):
        actual = self._ambitos[-1]
        if nombre in PREDEFINIDAS:
            self._error(f"'{nombre}' es el nombre de una función predefinida y no puede redefinirse", nodo)
            return None
        if nombre in actual:
            previo = actual[nombre]
            self._error(f"'{nombre}' ya fue declarado en este ámbito (línea {previo.linea})", nodo)
            return None
        simbolo = Simbolo(nombre, categoria, tipo, self._etiqueta_ambito(), nodo.linea, nodo.col, parametros)
        actual[nombre] = simbolo
        if registrar:
            self.simbolos.append(simbolo)
        return simbolo

    def _buscar(self, nombre):
        for ambito in reversed(self._ambitos):
            if nombre in ambito:
                return ambito[nombre]
        return None

    @staticmethod
    def _compatible(destino, origen):
        return origen == ERROR or destino == origen or (destino == "real" and origen == "entero")

    def _bloque(self, sentencias, simbolos_previos=()):
        """Analiza una lista de sentencias en un ámbito nuevo."""
        self._ambitos.append({})
        self._nivel_bloque += 1
        for simbolo in simbolos_previos:
            self._ambitos[-1][simbolo.nombre] = simbolo
        for s in sentencias:
            self._sentencia(s)
        self._nivel_bloque -= 1
        self._ambitos.pop()

    # ------------------------------------------------------------------ API
    def analizar(self, programa: ast.Programa):
        self._ambitos = [{}]
        # Primera pasada: las acciones del nivel principal se conocen desde el
        # inicio, así pueden llamarse entre sí sin importar el orden.
        for s in programa.sentencias:
            if isinstance(s, ast.Accion):
                self._registrar_accion(s)
        for s in programa.sentencias:
            self._sentencia(s)
        return self.errores, self.simbolos

    def _registrar_accion(self, accion):
        tipos = [t for t, _ in accion.parametros]
        self._declarar(accion.nombre, "accion", accion.tipo_retorno or NADA, accion, tipos)

    # ------------------------------------------------------------------ sentencias
    def _sentencia(self, s):
        metodo = getattr(self, "_s_" + type(s).__name__)
        metodo(s)

    def _s_Declaracion(self, s: ast.Declaracion):
        if s.valor is not None:
            tipo_valor = self._tipo(s.valor)
            if not self._compatible(s.tipo, tipo_valor):
                self._error(f"no se puede asignar un valor de tipo '{tipo_valor}' a '{s.nombre}' "
                            f"(tipo '{s.tipo}')", s.valor)
        self._declarar(s.nombre, "constante" if s.constante else "variable", s.tipo, s)

    def _s_Asignacion(self, s: ast.Asignacion):
        simbolo = self._buscar(s.nombre)
        tipo_valor = self._tipo(s.valor)
        if simbolo is None:
            self._error(f"la variable '{s.nombre}' no ha sido declarada", s)
            return
        if simbolo.categoria == "accion":
            self._error(f"'{s.nombre}' es una acción, no una variable", s)
            return
        if simbolo.categoria in ("constante", "ciclo"):
            detalle = "variable del ciclo" if simbolo.categoria == "ciclo" else "constante"
            self._error(f"no se puede modificar '{s.nombre}': es una {detalle} de solo lectura", s)
            return
        destino = simbolo.tipo
        if s.operador == "=":
            if not self._compatible(destino, tipo_valor):
                self._error(f"no se puede asignar un valor de tipo '{tipo_valor}' a '{s.nombre}' "
                            f"(tipo '{destino}')", s.valor)
            return
        # asignaciones compuestas: += -= *= /=
        if tipo_valor == ERROR:
            return
        if s.operador == "+=" and destino == "cadena":
            return
        if destino not in NUMERICOS or tipo_valor not in NUMERICOS:
            self._error(f"el operador '{s.operador}' no se puede aplicar entre '{destino}' y '{tipo_valor}'", s)
        elif destino == "entero" and tipo_valor == "real":
            self._error(f"'{s.nombre}' es entero: '{s.operador}' con un real perdería los decimales", s)
        elif s.operador == "/=" and self._es_cero(s.valor):
            self._error("división entre cero", s.valor)

    def _s_Gritar(self, s: ast.Gritar):
        self._tipo(s.expresion)

    def _s_SentenciaLlamada(self, s: ast.SentenciaLlamada):
        self._tipo_llamada(s.llamada)

    def _condicion(self, expresion, palabra):
        tipo = self._tipo(expresion)
        if tipo not in ("logico", ERROR):
            self._error(f"la condición de '{palabra}' debe ser de tipo logico, pero es '{tipo}'", expresion)

    def _s_Condicional(self, s: ast.Condicional):
        self._condicion(s.condicion, "acaso")
        self._bloque(s.entonces)
        self._bloque(s.sino)

    def _s_Empujar(self, s: ast.Empujar):
        self._condicion(s.condicion, "empujar")
        self._profundidad_ciclos += 1
        self._bloque(s.cuerpo)
        self._profundidad_ciclos -= 1

    def _s_Ciclo(self, s: ast.Ciclo):
        for expresion, nombre in ((s.inicio, "inicial"), (s.fin, "final"), (s.paso, "de paso")):
            if expresion is None:
                continue
            tipo = self._tipo(expresion)
            if tipo not in ("entero", ERROR):
                self._error(f"el valor {nombre} del ciclo debe ser entero, pero es '{tipo}'", expresion)
        if s.paso is not None and self._es_cero(s.paso):
            self._error("el paso del ciclo no puede ser 0", s.paso)
        variable = Simbolo(s.variable, "ciclo", "entero", self._etiqueta_ambito() + " (ciclo)", s.linea, s.col)
        self.simbolos.append(variable)
        self._profundidad_ciclos += 1
        self._bloque(s.cuerpo, [variable])
        self._profundidad_ciclos -= 1

    def _s_Rebelarse(self, s):
        if self._profundidad_ciclos == 0:
            self._error("'rebelarse' solo puede usarse dentro de un ciclo", s)

    def _s_Persistir(self, s):
        if self._profundidad_ciclos == 0:
            self._error("'persistir' solo puede usarse dentro de un ciclo", s)

    def _s_Accion(self, s: ast.Accion):
        if self._accion_actual is not None or len(self._ambitos) > 1:
            self._error("las acciones solo pueden declararse en el nivel principal del programa", s)
            return
        # parámetros en un ámbito propio
        self._ambitos.append({})
        self._accion_actual = s
        ciclos_previos, self._profundidad_ciclos = self._profundidad_ciclos, 0
        for tipo, nombre in s.parametros:
            self._declarar(nombre, "parametro", tipo, s)
        # el cuerpo comparte ámbito con los parámetros (no se pueden redeclarar)
        for sentencia in s.cuerpo:
            self._sentencia(sentencia)
        if s.tipo_retorno and not self._siempre_devuelve(s.cuerpo):
            self._error(f"la acción '{s.nombre}' debe devolver un valor de tipo '{s.tipo_retorno}' "
                        f"en todos los caminos posibles", s)
        self._profundidad_ciclos = ciclos_previos
        self._accion_actual = None
        self._ambitos.pop()

    def _s_Devolver(self, s: ast.Devolver):
        accion = self._accion_actual
        if accion is None:
            self._error("'devolver' solo puede usarse dentro de una acción", s)
            if s.expresion is not None:
                self._tipo(s.expresion)
            return
        if s.expresion is None:
            if accion.tipo_retorno:
                self._error(f"la acción '{accion.nombre}' debe devolver un valor de tipo '{accion.tipo_retorno}'", s)
            return
        tipo = self._tipo(s.expresion)
        if accion.tipo_retorno is None:
            self._error(f"la acción '{accion.nombre}' no declara tipo de retorno: use 'devolver;' sin valor "
                        f"o agregue '-> tipo'", s)
        elif not self._compatible(accion.tipo_retorno, tipo):
            self._error(f"la acción '{accion.nombre}' devuelve '{accion.tipo_retorno}', "
                        f"pero aquí se devuelve '{tipo}'", s.expresion)

    def _siempre_devuelve(self, sentencias):
        for s in sentencias:
            if isinstance(s, ast.Devolver):
                return True
            if isinstance(s, ast.Condicional) and s.sino:
                if self._siempre_devuelve(s.entonces) and self._siempre_devuelve(s.sino):
                    return True
        return False

    # ------------------------------------------------------------------ expresiones
    @staticmethod
    def _es_cero(expresion):
        return isinstance(expresion, ast.Literal) and expresion.tipo in NUMERICOS and expresion.valor == 0

    def _tipo(self, e):
        """Tipo de una expresión que debe producir un valor."""
        tipo = self._tipo_crudo(e)
        if tipo == NADA:
            nombre = getattr(e, "nombre", "")
            self._error(f"la acción '{nombre}' no devuelve ningún valor y no puede usarse en una expresión", e)
            return ERROR
        return tipo

    def _tipo_crudo(self, e):
        return getattr(self, "_e_" + type(e).__name__)(e)

    def _e_Literal(self, e):
        return e.tipo

    def _e_Variable(self, e):
        simbolo = self._buscar(e.nombre)
        if simbolo is None:
            self._error(f"la variable '{e.nombre}' no ha sido declarada", e)
            return ERROR
        if simbolo.categoria == "accion":
            self._error(f"'{e.nombre}' es una acción: se usa con paréntesis, por ejemplo {e.nombre}()", e)
            return ERROR
        return simbolo.tipo

    def _e_Unaria(self, e: ast.Unaria):
        t = self._tipo(e.operando)
        if t == ERROR:
            return ERROR
        if e.operador == "-":
            if t in NUMERICOS:
                return t
            self._error(f"el operador '-' no se puede aplicar a un valor '{t}'", e)
        else:
            if t == "logico":
                return "logico"
            self._error(f"el operador '!' solo se aplica a valores logico, no a '{t}'", e)
        return ERROR

    def _e_Binaria(self, e: ast.Binaria):
        izq, der = self._tipo(e.izquierda), self._tipo(e.derecha)
        if izq == ERROR or der == ERROR:
            return ERROR
        op = e.operador
        numericos = izq in NUMERICOS and der in NUMERICOS
        resultado_numerico = "real" if "real" in (izq, der) else "entero"

        if op == "+":
            if "cadena" in (izq, der):
                return "cadena"          # concatenación: cadena + cualquier valor
            if numericos:
                return resultado_numerico
        elif op in ("-", "*", "/", "**"):
            if numericos:
                if op == "/" and self._es_cero(e.derecha):
                    self._error("división entre cero", e.derecha)
                    return ERROR
                return resultado_numerico
        elif op == "%":
            if izq == "entero" and der == "entero":
                if self._es_cero(e.derecha):
                    self._error("módulo entre cero", e.derecha)
                    return ERROR
                return "entero"
            self._error(f"el operador '%' requiere dos enteros, no '{izq}' y '{der}'", e)
            return ERROR
        elif op in ("<", ">", "<=", ">="):
            if numericos or (izq == "cadena" and der == "cadena"):
                return "logico"
        elif op in ("==", "!="):
            if numericos or izq == der:
                return "logico"
        elif op in ("&&", "||"):
            if izq == "logico" and der == "logico":
                return "logico"
            self._error(f"el operador '{op}' requiere dos valores logico, no '{izq}' y '{der}'", e)
            return ERROR

        self._error(f"el operador '{op}' no se puede aplicar entre '{izq}' y '{der}'", e)
        return ERROR

    def _e_Llamada(self, e: ast.Llamada):
        return self._tipo_llamada(e)

    def _tipo_llamada(self, e: ast.Llamada):
        tipos_args = [self._tipo(a) for a in e.argumentos]

        if e.nombre in PREDEFINIDAS:
            parametros, retorno = PREDEFINIDAS[e.nombre]
        else:
            simbolo = self._buscar(e.nombre)
            if simbolo is None:
                self._error(f"la acción '{e.nombre}' no ha sido declarada", e)
                return ERROR
            if simbolo.categoria != "accion":
                self._error(f"'{e.nombre}' no es una acción, es una {simbolo.categoria}", e)
                return ERROR
            parametros, retorno = simbolo.parametros, simbolo.tipo

        if len(tipos_args) != len(parametros):
            self._error(f"la acción '{e.nombre}' espera {len(parametros)} argumento(s) "
                        f"y recibió {len(tipos_args)}", e)
            return ERROR if retorno == "mismo" else (retorno if retorno != NADA else NADA)

        for indice, (esperado, recibido, nodo) in enumerate(zip(parametros, tipos_args, e.argumentos), 1):
            if recibido == ERROR:
                continue
            if esperado == "numero":
                correcto = recibido in NUMERICOS
            elif esperado == "cualquiera":
                correcto = True
            else:
                correcto = self._compatible(esperado, recibido)
            if not correcto:
                nombre_esperado = "entero o real" if esperado == "numero" else esperado
                self._error(f"argumento {indice} de '{e.nombre}': se esperaba '{nombre_esperado}' "
                            f"pero se recibió '{recibido}'", nodo)

        if retorno == "mismo":
            return tipos_args[0] if tipos_args and tipos_args[0] in NUMERICOS else ERROR
        return retorno


def analizar_semantica(programa):
    """Devuelve ``(errores, tabla_de_simbolos)``."""
    return AnalizadorSemantico().analizar(programa)
