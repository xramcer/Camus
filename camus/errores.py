"""Errores del compilador Camus.

Todas las fases (léxica, sintáctica, semántica y de ejecución) reportan sus
problemas como objetos ``ErrorCamus``; así la interfaz gráfica puede mostrarlos
todos en una misma tabla, sin importar de qué fase vengan.
"""

from dataclasses import dataclass
from typing import Optional

LEXICO = "Léxico"
SINTACTICO = "Sintáctico"
SEMANTICO = "Semántico"
EJECUCION = "Ejecución"


@dataclass
class ErrorCamus:
    """Un problema encontrado en el código fuente."""

    fase: str
    mensaje: str
    linea: Optional[int] = None
    columna: Optional[int] = None

    def __str__(self) -> str:
        if self.linea is not None and self.columna is not None:
            ubicacion = f" (línea {self.linea}, columna {self.columna})"
        elif self.linea is not None:
            ubicacion = f" (línea {self.linea})"
        else:
            ubicacion = ""
        return f"Error {self.fase.lower()}{ubicacion}: {self.mensaje}"


class ErrorEjecucion(Exception):
    """Se lanza durante la ejecución (división entre cero, ciclo infinito...)."""

    def __init__(self, mensaje: str, linea: Optional[int] = None, columna: Optional[int] = None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.linea = linea
        self.columna = columna


def columna_de(texto: str, posicion: int) -> int:
    """Convierte una posición absoluta (``lexpos`` de PLY) en columna (1 = primer carácter)."""
    inicio_linea = texto.rfind("\n", 0, posicion) + 1
    return posicion - inicio_linea + 1
