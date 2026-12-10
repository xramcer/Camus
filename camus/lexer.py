"""Análisis léxico de Camus (PLY).

Define los tokens, las palabras reservadas y las expresiones regulares del
lenguaje. Los errores léxicos no detienen el análisis: se acumulan en
``lexer.errores`` para poder mostrar todos de una vez.
"""

import sys

import ply.lex as lex

from .errores import LEXICO, ErrorCamus, columna_de

# ---------------------------------------------------------------------------
# Palabras reservadas: texto en Camus -> nombre del token
# ---------------------------------------------------------------------------
RESERVADAS = {
    # declaraciones
    "sea": "SEA",            # sea entero x = 1;      (variable)
    "roca": "ROCA",          # roca entero PI = 3;    (constante, como la roca de Sísifo)
    # tipos
    "entero": "T_ENTERO",
    "real": "T_REAL",
    "cadena": "T_CADENA",
    "logico": "T_LOGICO",
    # condicional
    "acaso": "ACASO",
    "contrario": "CONTRARIO",
    # ciclos
    "empujar": "EMPUJAR",    # ciclo con condición
    "ciclo": "CICLO",        # ciclo con contador
    "desde": "DESDE",
    "hasta": "HASTA",
    "paso": "PASO",
    "rebelarse": "REBELARSE",   # break
    "persistir": "PERSISTIR",   # continue
    # acciones (funciones)
    "accion": "ACCION",
    "devolver": "DEVOLVER",
    # entrada / salida
    "gritar": "GRITAR",
    # lógicos (los operadores lógicos son símbolos: &&, || y !)
    "cierto": "CIERTO",
    "falso": "FALSO",
}

TIPOS = ("entero", "real", "cadena", "logico")

tokens = [
    "ID", "ENTERO", "REAL", "CADENA",
    "MAS", "MENOS", "POR", "DIV", "MOD", "POT",
    "IGUAL", "MAS_IGUAL", "MENOS_IGUAL", "POR_IGUAL", "DIV_IGUAL",
    "IGUAL_IGUAL", "DIFERENTE", "MENOR", "MAYOR", "MENOR_IGUAL", "MAYOR_IGUAL",
    "Y", "O", "NO",
    "PAR_IZQ", "PAR_DER", "LLAVE_IZQ", "LLAVE_DER",
    "COMA", "PUNTO_COMA", "FLECHA",
] + list(RESERVADAS.values())

# Tokens que son operadores (para resumir los mensajes de error sintáctico)
OPERADORES = {
    "MAS", "MENOS", "POR", "DIV", "MOD", "POT", "IGUAL_IGUAL", "DIFERENTE", "MENOR",
    "MAYOR", "MENOR_IGUAL", "MAYOR_IGUAL", "Y", "O",
}
TOKENS_TIPO = {"T_ENTERO", "T_REAL", "T_CADENA", "T_LOGICO"}
INICIO_SENTENCIA = {"ACASO", "ACCION", "CICLO", "DEVOLVER", "EMPUJAR", "GRITAR", "PERSISTIR", "REBELARSE", "ROCA", "SEA", "ID"}
INICIO_EXPRESION = {"ID", "ENTERO", "REAL", "CADENA", "CIERTO", "FALSO", "PAR_IZQ", "NO"}

# Nombres legibles para los mensajes de error
NOMBRES_TOKEN = {
    "ID": "un identificador", "ENTERO": "un número entero", "REAL": "un número real",
    "CADENA": "una cadena", "MAS": "'+'", "MENOS": "'-'", "POR": "'*'", "DIV": "'/'",
    "MOD": "'%'", "POT": "'**'", "IGUAL": "'='", "MAS_IGUAL": "'+='", "MENOS_IGUAL": "'-='",
    "POR_IGUAL": "'*='", "DIV_IGUAL": "'/='", "IGUAL_IGUAL": "'=='", "DIFERENTE": "'!='",
    "MENOR": "'<'", "MAYOR": "'>'", "MENOR_IGUAL": "'<='", "MAYOR_IGUAL": "'>='",
    "Y": "'&&'", "O": "'||'", "NO": "'!'",
    "PAR_IZQ": "'('", "PAR_DER": "')'", "LLAVE_IZQ": "'{'", "LLAVE_DER": "'}'",
    "COMA": "','", "PUNTO_COMA": "';'", "FLECHA": "'->'",
}
for _texto, _token in RESERVADAS.items():
    NOMBRES_TOKEN[_token] = f"'{_texto}'"

# ---------------------------------------------------------------------------
# Símbolos simples (PLY los ordena de la expresión más larga a la más corta)
# ---------------------------------------------------------------------------
t_POT = r"\*\*"
t_POR_IGUAL = r"\*="
t_POR = r"\*"
t_MAS_IGUAL = r"\+="
t_MAS = r"\+"
t_FLECHA = r"->"
t_MENOS_IGUAL = r"-="
t_MENOS = r"-"
t_DIV_IGUAL = r"/="
t_DIV = r"/"
t_MOD = r"%"
t_IGUAL_IGUAL = r"=="
t_IGUAL = r"="
t_DIFERENTE = r"!="
t_NO = r"!"
t_Y = r"&&"
t_O = r"\|\|"
t_MENOR_IGUAL = r"<="
t_MENOR = r"<"
t_MAYOR_IGUAL = r">="
t_MAYOR = r">"
t_PAR_IZQ = r"\("
t_PAR_DER = r"\)"
t_LLAVE_IZQ = r"\{"
t_LLAVE_DER = r"\}"
t_COMA = r","
t_PUNTO_COMA = r";"

t_ignore = " \t\r"

_LETRA = "A-Za-zÁÉÍÓÚÜÑáéíóúüñ_"


def _registrar(t, mensaje, posicion=None):
    """Guarda un error léxico en el lexer que lo detectó."""
    pos = t.lexpos if posicion is None else posicion
    t.lexer.errores.append(
        ErrorCamus(LEXICO, mensaje, t.lexer.lineno, columna_de(t.lexer.lexdata, pos))
    )


# Las reglas-función se prueban en el orden en que aparecen: los comentarios
# antes que '/', los reales antes que los enteros, etc.
def t_COMENTARIO_BLOQUE(t):
    r"/\*(.|\n)*?\*/"
    t.lexer.lineno += t.value.count("\n")


def t_COMENTARIO_SIN_CERRAR(t):
    r"/\*(.|\n)*"
    _registrar(t, "comentario de bloque sin cerrar (falta '*/')")
    t.lexer.lineno += t.value.count("\n")


def t_COMENTARIO_LINEA(t):
    r"//[^\n]*"


def t_REAL(t):
    r"\d+\.\d+"
    t.value = float(t.value)
    return t


def t_REAL_INCOMPLETO(t):
    r"\d+\.(?!\d)"
    _registrar(t, f"número real incompleto '{t.value}': faltan dígitos después del punto")
    t.type = "REAL"                  # se devuelve un token válido para no provocar errores en cascada
    t.value = float(t.value[:-1])
    return t


def t_ID_INVALIDO(t):
    r"\d+[A-Za-zÁÉÍÓÚÜÑáéíóúüñ_][A-Za-zÁÉÍÓÚÜÑáéíóúüñ_0-9]*"
    _registrar(t, f"identificador inválido '{t.value}': un nombre no puede empezar con un dígito")
    t.type = "ID"
    return t


def t_ENTERO(t):
    r"\d+"
    t.value = int(t.value)
    return t


def t_CADENA(t):
    r'"([^"\\\n]|\\.)*"'
    crudo = t.value[1:-1]
    equivalencias = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}
    resultado = []
    i = 0
    while i < len(crudo):
        c = crudo[i]
        if c == "\\":
            siguiente = crudo[i + 1]
            if siguiente in equivalencias:
                resultado.append(equivalencias[siguiente])
            else:
                _registrar(t, f"secuencia de escape inválida '\\{siguiente}' (se permite \\n, \\t, \\\" y \\\\)",
                           t.lexpos + 1 + i)
                resultado.append(siguiente)
            i += 2
        else:
            resultado.append(c)
            i += 1
    t.value = "".join(resultado)
    return t


def t_CADENA_SIN_CERRAR(t):
    r'"([^"\\\n]|\\.)*'
    _registrar(t, "cadena sin comilla de cierre")
    t.type = "CADENA"
    t.value = t.value[1:]
    return t


def t_ID(t):
    r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ_][A-Za-zÁÉÍÓÚÜÑáéíóúüñ_0-9]*"
    t.type = RESERVADAS.get(t.value, "ID")
    return t


def t_nueva_linea(t):
    r"\n+"
    t.lexer.lineno += len(t.value)


def t_error(t):
    _registrar(t, f"carácter no reconocido {t.value[0]!r}")
    t.lexer.skip(1)


def crear_lexer():
    """Crea un lexer nuevo (con su propia lista de errores)."""
    lexer = lex.lex(module=sys.modules[__name__])
    lexer.errores = []
    lexer.lineno = 1
    return lexer


def tokenizar(codigo: str):
    """Devuelve ``(lista_de_tokens, errores)``.

    Cada token es una tupla ``(tipo, valor, linea, columna)``.
    """
    lexer = crear_lexer()
    lexer.input(codigo)
    lista = []
    for tok in lexer:
        lista.append((tok.type, tok.value, tok.lineno, columna_de(codigo, tok.lexpos)))
    return lista, list(lexer.errores)
