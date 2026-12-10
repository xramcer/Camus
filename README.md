# Camus

Camus es un lenguaje de programación en español con su propio editor y compilador.
Se pueden escribir programas en el editor, analizarlos (léxico, sintáctico y semántico)
y ejecutarlos. Si el código tiene errores, se muestran con línea y columna.

> *«Hay que imaginar a Sísifo feliz.»* — Albert Camus

- **Análisis léxico y sintáctico:** [PLY](https://www.dabeaz.com/ply/) (`lex` y `yacc`)
- **Interfaz gráfica:** PyQt6, con la ventana diseñada en Qt Designer (`ide/interfaz.ui`)
- **Lenguaje de implementación:** Python 3.10 o superior

## Requisitos

- Python 3.10+
- Dependencias: `PyQt6` y `ply` (ver `requirements.txt`)

## Instalación

```bash
git clone <URL-DEL-REPOSITORIO>
cd Camus

# opcional, recomendado: entorno virtual
python -m venv .venv
source .venv/bin/activate        # en Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

## Uso

```bash
python main.py                     # abre el editor (IDE)
python main.py programa.cam        # analiza y ejecuta un programa en la consola
python main.py programa.cam --analizar                  # solo analiza, sin ejecutar
python main.py programa.cam --tokens --simbolos --arbol # muestra además cada fase
```

### El editor

| Acción | Atajo |
|---|---|
| Nuevo / Abrir / Guardar | `Ctrl+N` / `Ctrl+O` / `Ctrl+S` |
| Copiar / Cortar / Pegar | `Ctrl+C` / `Ctrl+X` / `Ctrl+V` |
| Deshacer / Rehacer | `Ctrl+Z` / `Ctrl+Y` |
| Buscar / siguiente / anterior | `Ctrl+F` / `F3` / `Shift+F3` |
| Analizar (sin ejecutar) | `F5` |
| Ejecutar | `F6` |
| Limpiar consola | `Ctrl+L` |

Debajo del editor hay cinco pestañas: **Consola** (salida del programa), **Errores**
(doble clic en un error lleva el cursor a esa posición), **Tokens**, **Símbolos** y
**Árbol (AST)**. El menú *Archivo → Abrir ejemplo* carga los programas de `ejemplos/`.

## El lenguaje

Los programas se guardan con extensión `.cam`.

```
// Comentario de una línea
/* Comentario
   de varias líneas */

roca entero CIMA = 10;          // constante: no se puede modificar
sea entero posicion = 0;        // variable
sea cadena nombre = "Sísifo";

accion empuja(entero fuerza) -> entero {
    devolver fuerza * 2;
}

empujar posicion < CIMA {
    posicion += empuja(1);
    acaso posicion == 6 {
        gritar("¡La roca cae!");
        posicion = 0;
        persistir;
    }
}
gritar(nombre + " llegó a la cima");
```

### Tipos

| Tipo | Ejemplo | Valor por defecto |
|---|---|---|
| `entero` | `42` | `0` |
| `real` | `3.14` | `0.0` |
| `cadena` | `"hola\n"` | `""` |
| `logico` | `cierto`, `falso` | `falso` |

Un `entero` puede guardarse en una variable `real`, pero no al revés.
En las cadenas se permiten los escapes `\n`, `\t`, `\"` y `\\`.

### Instrucciones

| Instrucción | Sintaxis |
|---|---|
| Variable | `sea tipo nombre;` o `sea tipo nombre = expresión;` |
| Constante | `roca tipo NOMBRE = expresión;` |
| Asignación | `x = e;` `x += e;` `x -= e;` `x *= e;` `x /= e;` |
| Salida | `gritar(expresión);` |
| Condicional | `acaso cond { … } contrario acaso cond { … } contrario { … }` |
| Ciclo con condición | `empujar cond { … }` |
| Ciclo con contador | `ciclo i desde a hasta b { … }` o `ciclo i desde a hasta b paso n { … }` |
| Salir del ciclo | `rebelarse;` |
| Saltar a la siguiente vuelta | `persistir;` |
| Acción (función) | `accion nombre(tipo a, tipo b) -> tipo { … devolver e; }` |
| Acción sin retorno | `accion nombre(tipo a) { … }` |

Notas:
- Los paréntesis de las condiciones son opcionales: `acaso x > 1 { … }`.
- `ciclo` incluye el valor final y la variable del ciclo es de solo lectura.
  Con `paso` negativo cuenta hacia atrás.
- Las acciones se declaran solo en el nivel principal y pueden usarse antes de su declaración.
  Pueden ser recursivas.
- Los bloques `{ }` crean un ámbito nuevo; una variable interna puede tapar a una externa.

### Operadores (de menor a mayor precedencia)

| Operadores | Descripción |
|---|---|
| `\|\|` | O lógico |
| `&&` | Y lógico |
| `==` `!=` | Igualdad |
| `<` `>` `<=` `>=` | Comparación |
| `+` `-` | Suma y resta (con `cadena`, `+` concatena) |
| `*` `/` `%` | Multiplicación, división, módulo |
| `-` `!` (unarios) | Negativo y negación |
| `**` | Potencia (asocia a la derecha) |

La división entre dos enteros da un entero (se trunca hacia cero): `7 / 2` es `3`.
El operador `%` solo acepta enteros.

### Acciones predefinidas

| Acción | Descripción |
|---|---|
| `raiz(n)` | Raíz cuadrada (real) |
| `absoluto(n)` | Valor absoluto |
| `longitud(c)` | Cantidad de caracteres de una cadena |
| `aCadena(x)` | Convierte cualquier valor a cadena |
| `aEntero(x)` | Convierte a entero (trunca los decimales) |
| `aReal(x)` | Convierte a real |

## Qué errores detecta

| Fase | Ejemplos |
|---|---|
| **Léxico** | carácter no reconocido, cadena sin cerrar, número como `3.`, identificador que empieza con dígito, comentario sin cerrar |
| **Sintáctico** | falta `;`, falta `}` o `)`, expresión incompleta, tipo faltante en una declaración |
| **Semántico** | variable no declarada o repetida, tipos incompatibles, modificar una constante, condición que no es `logico`, llamadas con argumentos incorrectos, `rebelarse` fuera de un ciclo, `devolver` fuera de una acción, división entre cero literal |
| **Ejecución** | división entre cero, raíz de un negativo, conversión inválida, ciclo infinito o recursión sin fin |

El análisis semántico solo corre si no hay errores léxicos ni sintácticos.

## Ejemplos

En la carpeta `ejemplos/`:

| Archivo | Qué muestra |
|---|---|
| `hola.cam` | Variables, constantes y condicional |
| `sisifo.cam` | Ciclos, `rebelarse`, `persistir` y acciones |
| `factorial.cam` | Recursión y `ciclo` con paso negativo |
| `primos_fibonacci.cam` | Acciones con retorno lógico y entero |
| `textos.cam` | Cadenas, escapes y conversiones |
| `matematicas.cam` | Operadores y acciones matemáticas |
| `errores_lexicos.cam` | Programa con errores léxicos |
| `errores_sintacticos.cam` | Programa con errores sintácticos |
| `errores_semanticos.cam` | Programa con errores semánticos |
| `error_ejecucion.cam` | Código válido que falla al ejecutarse |

## Pruebas

```bash
python -m unittest discover -s tests -t .
```

## Estructura del proyecto

```
Camus/
├── main.py              # punto de entrada (IDE o consola)
├── requirements.txt
├── camus/               # el compilador
│   ├── lexer.py         # tokens y expresiones regulares (PLY lex)
│   ├── parser.py        # gramática (PLY yacc)
│   ├── ast.py           # nodos del árbol sintáctico
│   ├── semantico.py     # tipos, ámbitos y tabla de símbolos
│   ├── interprete.py    # ejecución del programa
│   ├── compilador.py    # une todas las fases
│   └── errores.py
├── ide/                 # el editor
│   ├── interfaz.ui      # ventana diseñada en Qt Designer
│   ├── ventana.py       # lógica de la ventana
│   └── editor.py        # editor con números de línea y colores
├── ejemplos/            # programas de ejemplo (.cam)
└── tests/               # pruebas automáticas
```

## Equipo

| Integrante | Rol |
|---|---|
| _Nombre_ | _Rol_ |
| _Nombre_ | _Rol_ |
