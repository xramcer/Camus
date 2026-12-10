"""Nodos del árbol sintáctico (AST) de Camus.

Cada nodo guarda la ``linea`` y ``col`` donde empieza en el código fuente, para
poder reportar errores semánticos y de ejecución con ubicación exacta.
"""

from dataclasses import dataclass, field, fields, is_dataclass
from typing import List, Optional, Tuple


@dataclass(kw_only=True)
class Nodo:
    linea: int = 0
    col: int = 0


# ----------------------------- Programa y sentencias -----------------------------
@dataclass
class Programa(Nodo):
    sentencias: List[Nodo] = field(default_factory=list)


@dataclass
class Declaracion(Nodo):
    tipo: str
    nombre: str
    valor: Optional[Nodo]
    constante: bool = False


@dataclass
class Asignacion(Nodo):
    nombre: str
    operador: str          # '=', '+=', '-=', '*=', '/='
    valor: Nodo


@dataclass
class Gritar(Nodo):
    expresion: Nodo


@dataclass
class Condicional(Nodo):
    condicion: Nodo
    entonces: List[Nodo]
    sino: List[Nodo]       # un 'contrario acaso' se guarda como [Condicional]


@dataclass
class Empujar(Nodo):       # ciclo con condición
    condicion: Nodo
    cuerpo: List[Nodo]


@dataclass
class Ciclo(Nodo):         # ciclo con contador
    variable: str
    inicio: Nodo
    fin: Nodo
    paso: Optional[Nodo]
    cuerpo: List[Nodo]


@dataclass
class Rebelarse(Nodo):
    pass


@dataclass
class Persistir(Nodo):
    pass


@dataclass
class Accion(Nodo):
    nombre: str
    parametros: List[Tuple[str, str]]   # [(tipo, nombre), ...]
    tipo_retorno: Optional[str]         # None = no devuelve valor
    cuerpo: List[Nodo]


@dataclass
class Devolver(Nodo):
    expresion: Optional[Nodo]


@dataclass
class SentenciaLlamada(Nodo):
    llamada: "Llamada"


# --------------------------------- Expresiones ---------------------------------
@dataclass
class Binaria(Nodo):
    operador: str
    izquierda: Nodo
    derecha: Nodo


@dataclass
class Unaria(Nodo):
    operador: str          # '-' o '!'
    operando: Nodo


@dataclass
class Literal(Nodo):
    valor: object
    tipo: str


@dataclass
class Variable(Nodo):
    nombre: str


@dataclass
class Llamada(Nodo):
    nombre: str
    argumentos: List[Nodo]


def a_texto(nodo, nivel: int = 0) -> str:
    """Dibuja el árbol con sangría (para mostrarlo en el IDE)."""
    sangria = "  " * nivel
    if isinstance(nodo, list):
        return "\n".join(a_texto(n, nivel) for n in nodo)
    if not is_dataclass(nodo):
        return f"{sangria}{nodo!r}"

    simples, hijos = [], []
    for campo in fields(nodo):
        if campo.name in ("linea", "col"):
            continue
        valor = getattr(nodo, campo.name)
        if is_dataclass(valor) or (isinstance(valor, list) and valor and any(is_dataclass(v) for v in valor)):
            hijos.append((campo.name, valor))
        elif valor is not None and valor != []:
            simples.append(f"{campo.name}={valor!r}")

    lineas = [f"{sangria}{type(nodo).__name__}" + (f" ({', '.join(simples)})" if simples else "")]
    for nombre, valor in hijos:
        lineas.append(f"{sangria}  {nombre}:")
        lineas.append(a_texto(valor, nivel + 2))
    return "\n".join(lineas)
