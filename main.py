"""Punto de entrada de Camus.

    python main.py                       abre el editor (IDE)
    python main.py programa.cam          analiza y ejecuta el programa en consola
    python main.py programa.cam --analizar   solo analiza (sin ejecutar)
    python main.py programa.cam --tokens --simbolos --arbol   muestra además cada fase
"""

import sys

from camus import compilador
from camus.ast import a_texto


def abrir_ide():
    from PyQt6.QtWidgets import QApplication

    from ide.ventana import VentanaCamus

    app = QApplication(sys.argv)
    app.setApplicationName("Camus")
    ventana = VentanaCamus()
    ventana.show()
    return app.exec()


def titulo(texto):
    print(f"\n==== {texto} ====")


def ejecutar_en_consola(argumentos):
    ruta = next(a for a in argumentos if not a.startswith("--"))
    with open(ruta, encoding="utf-8") as f:
        codigo = f.read()

    solo_analizar = "--analizar" in argumentos
    resultado = compilador.analizar(codigo) if solo_analizar else compilador.ejecutar(codigo)

    if "--tokens" in argumentos:
        titulo("TOKENS")
        for tipo, valor, linea, columna in resultado.tokens:
            print(f"{linea:>3}:{columna:<3} {tipo:<14} {valor!r}")
    if "--arbol" in argumentos and resultado.arbol is not None:
        titulo("ÁRBOL SINTÁCTICO")
        print(a_texto(resultado.arbol))
    if "--simbolos" in argumentos:
        titulo("TABLA DE SÍMBOLOS")
        for s in resultado.simbolos:
            print(f"{s.nombre:<14} {s.categoria:<10} {s.tipo:<8} {s.ambito:<18} línea {s.linea}")

    if resultado.salida:
        if len(argumentos) > 1:
            titulo("SALIDA")
        print("\n".join(resultado.salida))

    if resultado.errores:
        titulo("ERRORES")
        for e in resultado.errores:
            print(e)
        return 1
    if solo_analizar:
        print("✔ Código válido: sin errores léxicos, sintácticos ni semánticos.")
    return 0


def main():
    argumentos = sys.argv[1:]
    if not any(not a.startswith("--") for a in argumentos):
        return abrir_ide()
    return ejecutar_en_consola(argumentos)


if __name__ == "__main__":
    sys.exit(main())
