import unittest

import ply.yacc as yacc

from camus import ast
from camus.lexer import crear_lexer
from camus.parser import Gramatica, parsear


class Registro:
    """Logger de PLY que guarda los avisos (conflictos, tokens sin usar...)."""

    def __init__(self):
        self.avisos = []

    def warning(self, msg, *args):
        self.avisos.append(msg % args if args else msg)

    error = critical = info = debug = warning


def arbol(codigo):
    a, errores = parsear(codigo, crear_lexer())
    return a, errores


class PruebasParser(unittest.TestCase):
    def test_gramatica_sin_conflictos(self):
        registro = Registro()
        Gramatica(errorlog=registro)
        self.assertEqual(registro.avisos, [])

    def test_programa_vacio(self):
        a, e = arbol("")
        self.assertEqual(e, [])
        self.assertEqual(a.sentencias, [])

    def test_declaracion_y_precedencia(self):
        a, e = arbol("sea entero x = 1 + 2 * 3;")
        self.assertEqual(e, [])
        suma = a.sentencias[0].valor
        self.assertEqual(suma.operador, "+")
        self.assertEqual(suma.derecha.operador, "*")

    def test_menos_unario_y_potencia(self):
        a, _ = arbol("gritar(-2 ** 2);")
        unaria = a.sentencias[0].expresion
        self.assertIsInstance(unaria, ast.Unaria)
        self.assertEqual(unaria.operando.operador, "**")

    def test_potencia_asocia_a_la_derecha(self):
        a, _ = arbol("gritar(2 ** 3 ** 2);")
        raiz = a.sentencias[0].expresion
        self.assertEqual(raiz.derecha.operador, "**")

    def test_logicos_menor_precedencia_que_comparacion(self):
        a, _ = arbol("gritar(1 < 2 && 3 < 4 || cierto);")
        o = a.sentencias[0].expresion
        self.assertEqual(o.operador, "||")
        self.assertEqual(o.izquierda.operador, "&&")

    def test_contrario_acaso(self):
        a, e = arbol("acaso cierto { } contrario acaso falso { } contrario { gritar(1); }")
        self.assertEqual(e, [])
        c = a.sentencias[0]
        self.assertIsInstance(c.sino[0], ast.Condicional)
        self.assertEqual(len(c.sino[0].sino), 1)

    def test_accion_con_parametros_y_retorno(self):
        a, e = arbol("accion suma(entero a, real b) -> real { devolver a + b; }")
        self.assertEqual(e, [])
        f = a.sentencias[0]
        self.assertEqual(f.parametros, [("entero", "a"), ("real", "b")])
        self.assertEqual(f.tipo_retorno, "real")

    def test_ciclo_con_paso(self):
        a, e = arbol("ciclo i desde 10 hasta 1 paso -1 { }")
        self.assertEqual(e, [])
        self.assertIsNotNone(a.sentencias[0].paso)

    def test_posiciones_en_nodos(self):
        a, _ = arbol("\n\n  sea entero x = 1;")
        d = a.sentencias[0]
        self.assertEqual((d.linea, d.col), (3, 3))

    # ---- errores
    def test_falta_punto_y_coma(self):
        _, e = arbol("sea entero x = 5\ngritar(x);")
        self.assertEqual(len(e), 1)
        self.assertIn("falta ';'", e[0].mensaje)
        self.assertEqual(e[0].linea, 1)

    def test_expresion_incompleta(self):
        _, e = arbol("gritar(1 + );")
        self.assertEqual(len(e), 1)
        self.assertIn("expresión", e[0].mensaje)

    def test_bloque_sin_cerrar(self):
        _, e = arbol("acaso cierto {\n gritar(1);")
        self.assertEqual(len(e), 1)
        self.assertIn("'}'", e[0].mensaje)

    def test_tipo_faltante(self):
        _, e = arbol("sea x = 5;")
        self.assertEqual(len(e), 1)
        self.assertIn("tipo", e[0].mensaje)

    def test_recuperacion_reporta_varios_errores(self):
        _, e = arbol("sea x = 1;\nsea entero = 2;\ngritar(3 +);\n")
        self.assertEqual([x.linea for x in e], [1, 2, 3])

    def test_el_parser_es_reutilizable(self):
        _, e1 = arbol("sea entero = ;")
        _, e2 = arbol("sea entero x = 1;")
        self.assertTrue(e1)
        self.assertEqual(e2, [])


if __name__ == "__main__":
    unittest.main()
