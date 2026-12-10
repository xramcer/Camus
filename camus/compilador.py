"""Orquesta todas las fases: léxico -> sintáctico -> semántico -> ejecución."""

from dataclasses import dataclass, field
from typing import List, Optional

from . import ast
from .errores import ErrorCamus
from .interprete import ejecutar_programa
from .lexer import crear_lexer, tokenizar
from .parser import parsear
from .semantico import Simbolo, analizar_semantica


@dataclass
class Resultado:
    codigo: str
    errores: List[ErrorCamus] = field(default_factory=list)
    tokens: list = field(default_factory=list)          # (tipo, valor, linea, columna)
    arbol: Optional[ast.Programa] = None
    simbolos: List[Simbolo] = field(default_factory=list)
    salida: List[str] = field(default_factory=list)
    ejecutado: bool = False

    @property
    def valido(self) -> bool:
        """El código es válido si no tiene errores léxicos, sintácticos ni semánticos."""
        return not self.errores


def _orden(error: ErrorCamus):
    return (error.linea or 0, error.columna or 0)


def analizar(codigo: str) -> Resultado:
    """Analiza el código (sin ejecutarlo)."""
    resultado = Resultado(codigo)
    resultado.tokens, _ = tokenizar(codigo)

    lexer = crear_lexer()
    arbol, errores_sintacticos = parsear(codigo, lexer)
    # Un error léxico suele provocar un error sintáctico en la misma línea
    # (el carácter descartado deja la instrucción incompleta): se muestra solo el léxico.
    lineas_lexicas = {e.linea for e in lexer.errores}
    errores_sintacticos = [e for e in errores_sintacticos if e.linea not in lineas_lexicas]
    errores = list(lexer.errores) + errores_sintacticos

    if not errores:
        # la semántica solo tiene sentido sobre un árbol completo y correcto
        errores_semanticos, simbolos = analizar_semantica(arbol)
        errores += errores_semanticos
        resultado.simbolos = simbolos
        resultado.arbol = arbol

    resultado.errores = sorted(errores, key=_orden)
    return resultado


def ejecutar(codigo: str) -> Resultado:
    """Analiza y, si el código es válido, lo ejecuta."""
    resultado = analizar(codigo)
    if resultado.valido:
        salida, errores = ejecutar_programa(resultado.arbol)
        resultado.salida = salida
        resultado.errores = errores
        resultado.ejecutado = True
    return resultado
