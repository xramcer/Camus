"""Intérprete de Camus: recorre el AST y ejecuta el programa.

Solo se ejecuta código que ya pasó el análisis léxico, sintáctico y semántico,
por eso aquí no se vuelven a comprobar los tipos. Lo que sí puede fallar es
lo que depende de los valores (división entre cero, conversiones inválidas...)
y los límites de seguridad (ciclos infinitos, recursión sin fin).
"""

import math
import sys
import time

from . import ast
from .errores import EJECUCION, ErrorCamus, ErrorEjecucion

MAX_PASOS = 3_000_000          # sentencias + iteraciones + llamadas
MAX_SEGUNDOS = 8.0
MAX_PROFUNDIDAD = 150          # llamadas anidadas
MAX_LINEAS_SALIDA = 20_000

VALORES_POR_DEFECTO = {"entero": 0, "real": 0.0, "cadena": "", "logico": False}


class _Romper(Exception):
    pass


class _Persistir(Exception):
    pass


class _Devolver(Exception):
    def __init__(self, valor):
        self.valor = valor


class Entorno:
    """Un ámbito de ejecución: nombre -> [tipo, valor]."""

    def __init__(self, padre=None):
        self.variables = {}
        self.padre = padre

    def definir(self, nombre, tipo, valor):
        self.variables[nombre] = [tipo, valor]

    def buscar(self, nombre):
        entorno = self
        while entorno is not None:
            if nombre in entorno.variables:
                return entorno.variables[nombre]
            entorno = entorno.padre
        raise KeyError(nombre)


def formatear(valor):
    """Cómo se muestra un valor con ``gritar``."""
    if isinstance(valor, bool):
        return "cierto" if valor else "falso"
    return str(valor)


def _truncar_division(a, b):
    cociente = abs(a) // abs(b)
    return -cociente if (a < 0) != (b < 0) else cociente


class Interprete:
    def __init__(self, programa: ast.Programa):
        self.programa = programa
        self.salida = []
        self.acciones = {}
        self.global_ = Entorno()
        self._pasos = 0
        self._inicio = 0.0
        self._profundidad = 0

    # ------------------------------------------------------------------ API
    def ejecutar(self):
        """Ejecuta el programa. Devuelve ``(salida, errores)``."""
        limite_previo = sys.getrecursionlimit()
        sys.setrecursionlimit(max(limite_previo, 12000))
        self._inicio = time.monotonic()
        errores = []
        try:
            for s in self.programa.sentencias:
                if isinstance(s, ast.Accion):
                    self.acciones[s.nombre] = s
            for s in self.programa.sentencias:
                self._ejecutar(s, self.global_)
        except ErrorEjecucion as e:
            errores.append(ErrorCamus(EJECUCION, e.mensaje, e.linea, e.columna))
        except RecursionError:
            errores.append(ErrorCamus(EJECUCION, "desbordamiento de pila: demasiadas llamadas anidadas"))
        finally:
            sys.setrecursionlimit(limite_previo)
        return self.salida, errores

    # ------------------------------------------------------------------ control
    def _fallar(self, mensaje, nodo):
        raise ErrorEjecucion(mensaje, nodo.linea, nodo.col)

    def _tick(self, nodo):
        self._pasos += 1
        if self._pasos > MAX_PASOS or (self._pasos % 5000 == 0 and time.monotonic() - self._inicio > MAX_SEGUNDOS):
            self._fallar("se excedió el límite de ejecución (¿ciclo infinito?)", nodo)

    def _bloque(self, sentencias, entorno):
        for s in sentencias:
            self._ejecutar(s, entorno)

    def _ejecutar(self, s, entorno):
        self._tick(s)
        getattr(self, "_x_" + type(s).__name__)(s, entorno)

    # ------------------------------------------------------------------ sentencias
    def _x_Declaracion(self, s, entorno):
        if s.valor is not None:
            valor = self._coaccionar(s.tipo, self._evaluar(s.valor, entorno))
        else:
            valor = VALORES_POR_DEFECTO[s.tipo]
        entorno.definir(s.nombre, s.tipo, valor)

    def _x_Asignacion(self, s, entorno):
        celda = entorno.buscar(s.nombre)
        nuevo = self._evaluar(s.valor, entorno)
        if s.operador != "=":
            nuevo = self._operar(s.operador[0], celda[1], nuevo, s)
        celda[1] = self._coaccionar(celda[0], nuevo)

    def _x_Gritar(self, s, entorno):
        if len(self.salida) >= MAX_LINEAS_SALIDA:
            self._fallar("se excedió el máximo de líneas de salida", s)
        self.salida.append(formatear(self._evaluar(s.expresion, entorno)))

    def _x_SentenciaLlamada(self, s, entorno):
        self._evaluar(s.llamada, entorno)

    def _x_Condicional(self, s, entorno):
        rama = s.entonces if self._evaluar(s.condicion, entorno) else s.sino
        self._bloque(rama, Entorno(entorno))

    def _x_Empujar(self, s, entorno):
        while self._evaluar(s.condicion, entorno):
            self._tick(s)
            try:
                self._bloque(s.cuerpo, Entorno(entorno))
            except _Persistir:
                continue
            except _Romper:
                break

    def _x_Ciclo(self, s, entorno):
        inicio = self._evaluar(s.inicio, entorno)
        fin = self._evaluar(s.fin, entorno)
        paso = self._evaluar(s.paso, entorno) if s.paso is not None else 1
        if paso == 0:
            self._fallar("el paso del ciclo no puede ser 0", s)
        i = inicio
        while (i <= fin) if paso > 0 else (i >= fin):
            self._tick(s)
            interno = Entorno(entorno)
            interno.definir(s.variable, "entero", i)
            try:
                self._bloque(s.cuerpo, interno)
            except _Persistir:
                pass
            except _Romper:
                break
            i += paso

    def _x_Rebelarse(self, s, entorno):
        raise _Romper()

    def _x_Persistir(self, s, entorno):
        raise _Persistir()

    def _x_Accion(self, s, entorno):
        pass        # ya registrada antes de empezar

    def _x_Devolver(self, s, entorno):
        raise _Devolver(self._evaluar(s.expresion, entorno) if s.expresion is not None else None)

    # ------------------------------------------------------------------ expresiones
    @staticmethod
    def _coaccionar(tipo, valor):
        """Un entero guardado en una variable real se vuelve float."""
        if tipo == "real" and type(valor) is int:
            return float(valor)
        return valor

    def _evaluar(self, e, entorno):
        return getattr(self, "_v_" + type(e).__name__)(e, entorno)

    def _v_Literal(self, e, entorno):
        return e.valor

    def _v_Variable(self, e, entorno):
        return entorno.buscar(e.nombre)[1]

    def _v_Unaria(self, e, entorno):
        valor = self._evaluar(e.operando, entorno)
        return (not valor) if e.operador == "!" else -valor

    def _v_Binaria(self, e, entorno):
        op = e.operador
        izq = self._evaluar(e.izquierda, entorno)
        if op == "&&":                       # cortocircuito
            return bool(izq) and bool(self._evaluar(e.derecha, entorno))
        if op == "||":
            return bool(izq) or bool(self._evaluar(e.derecha, entorno))
        der = self._evaluar(e.derecha, entorno)
        return self._operar(op, izq, der, e)

    def _operar(self, op, a, b, nodo):
        if op == "+":
            if isinstance(a, str) or isinstance(b, str):
                return formatear(a) + formatear(b)
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if b == 0:
                self._fallar("división entre cero", nodo)
            if type(a) is int and type(b) is int:
                return _truncar_division(a, b)
            return a / b
        if op == "%":
            if b == 0:
                self._fallar("módulo entre cero", nodo)
            return a - b * _truncar_division(a, b)
        if op == "**":
            return self._potencia(a, b, nodo)
        if op == "==":
            return a == b
        if op == "!=":
            return a != b
        if op == "<":
            return a < b
        if op == ">":
            return a > b
        if op == "<=":
            return a <= b
        if op == ">=":
            return a >= b
        raise AssertionError(f"operador desconocido {op}")

    def _potencia(self, a, b, nodo):
        if type(a) is int and type(b) is int:
            if b < 0:
                self._fallar("exponente negativo en una potencia entera (use un valor real)", nodo)
            if abs(a) > 1 and b > 5000:
                self._fallar("el exponente es demasiado grande", nodo)
            return a ** b
        try:
            resultado = math.pow(a, b)
        except OverflowError:
            self._fallar("el resultado de la potencia es demasiado grande", nodo)
        except ValueError:
            self._fallar("la potencia no tiene resultado real para esos valores", nodo)
        return resultado

    # ------------------------------------------------------------------ llamadas
    def _v_Llamada(self, e, entorno):
        argumentos = [self._evaluar(a, entorno) for a in e.argumentos]
        if e.nombre in self.acciones:
            return self._llamar_accion(self.acciones[e.nombre], argumentos, e)
        return self._predefinida(e, argumentos)

    def _llamar_accion(self, accion, argumentos, llamada):
        self._tick(llamada)
        if self._profundidad >= MAX_PROFUNDIDAD:
            self._fallar("desbordamiento de pila: demasiadas llamadas anidadas (¿recursión sin fin?)", llamada)
        local = Entorno(self.global_)
        for (tipo, nombre), valor in zip(accion.parametros, argumentos):
            local.definir(nombre, tipo, self._coaccionar(tipo, valor))
        self._profundidad += 1
        try:
            self._bloque(accion.cuerpo, local)
        except _Devolver as r:
            return self._coaccionar(accion.tipo_retorno, r.valor)
        finally:
            self._profundidad -= 1
        return None

    def _predefinida(self, e, args):
        nombre = e.nombre
        if nombre == "raiz":
            if args[0] < 0:
                self._fallar("no existe la raíz cuadrada de un número negativo", e)
            return math.sqrt(args[0])
        if nombre == "absoluto":
            return abs(args[0])
        if nombre == "longitud":
            return len(args[0])
        if nombre == "aCadena":
            return formatear(args[0])
        if nombre == "aEntero":
            return self._convertir(args[0], int, "entero", e)
        if nombre == "aReal":
            return self._convertir(args[0], float, "real", e)
        raise AssertionError(f"acción predefinida desconocida {nombre}")

    def _convertir(self, valor, destino, nombre_tipo, nodo):
        try:
            if isinstance(valor, str):
                return destino(valor.strip())
            if isinstance(valor, float) and destino is int:
                return int(valor)           # trunca hacia cero
            return destino(valor)
        except (ValueError, OverflowError):
            self._fallar(f"no se puede convertir {valor!r} a {nombre_tipo}", nodo)


def ejecutar_programa(programa):
    return Interprete(programa).ejecutar()
