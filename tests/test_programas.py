import os
import unittest

from camus.compilador import ejecutar

CARPETA = os.path.join(os.path.dirname(__file__), "..", "ejemplos")


def correr(codigo):
    return ejecutar(codigo)


def salida(codigo):
    r = correr(codigo)
    assert r.valido, [str(e) for e in r.errores]
    return r.salida


def leer(nombre):
    with open(os.path.join(CARPETA, nombre), encoding="utf-8") as f:
        return f.read()


class PruebasEjecucion(unittest.TestCase):
    def test_aritmetica_entera(self):
        self.assertEqual(salida("gritar(7 / 2); gritar(-7 / 2); gritar(7 % 3); gritar(-7 % 3);"), ["3", "-3", "1", "-1"])

    def test_aritmetica_real_y_potencias(self):
        self.assertEqual(salida("gritar(7.0 / 2); gritar(2 ** 10); gritar(2.0 ** 0.5 > 1.41);"), ["3.5", "1024", "cierto"])

    def test_precedencia(self):
        self.assertEqual(salida("gritar(1 + 2 * 3); gritar((1 + 2) * 3); gritar(-2 ** 2);"), ["7", "9", "-4"])

    def test_concatenacion_y_logicos(self):
        self.assertEqual(salida('gritar("a" + 1 + cierto);'), ["a1cierto"])

    def test_cortocircuito(self):
        # si no hubiera cortocircuito, 1 / cero fallaría
        codigo = "sea entero cero = 0;\nsea logico r = cero == 0 || 1 / cero > 1;\ngritar(r);"
        self.assertEqual(salida(codigo), ["cierto"])

    def test_entero_en_variable_real_se_convierte(self):
        self.assertEqual(salida("sea real r = 3; gritar(r);"), ["3.0"])

    def test_valores_por_defecto(self):
        self.assertEqual(salida("sea entero a; sea real b; sea cadena c; sea logico d; gritar(a); gritar(b); gritar(c); gritar(d);"),
                         ["0", "0.0", "", "falso"])

    def test_ambitos_y_sombreado(self):
        codigo = "sea entero x = 1;\nacaso cierto { sea entero x = 2; x += 5; gritar(x); }\ngritar(x);"
        self.assertEqual(salida(codigo), ["7", "1"])

    def test_bloque_modifica_variable_externa(self):
        self.assertEqual(salida("sea entero x = 1; acaso cierto { x = 9; } gritar(x);"), ["9"])

    def test_ciclo_con_contador(self):
        self.assertEqual(salida("ciclo i desde 1 hasta 3 { gritar(i); }"), ["1", "2", "3"])
        self.assertEqual(salida("ciclo i desde 3 hasta 1 paso -1 { gritar(i); }"), ["3", "2", "1"])
        self.assertEqual(salida("ciclo i desde 3 hasta 1 { gritar(i); }"), [])

    def test_empujar_rebelarse_persistir(self):
        codigo = ("sea entero n = 0;\nempujar cierto {\n n += 1;\n acaso n == 2 { persistir; }\n"
                  " acaso n > 4 { rebelarse; }\n gritar(n);\n}")
        self.assertEqual(salida(codigo), ["1", "3", "4"])

    def test_recursion(self):
        codigo = "accion fib(entero n) -> entero { acaso n < 2 { devolver n; } devolver fib(n - 1) + fib(n - 2); }\ngritar(fib(15));"
        self.assertEqual(salida(codigo), ["610"])

    def test_accion_ve_variables_globales(self):
        codigo = "sea entero total = 10;\naccion suma(entero n) { total += n; }\nsuma(5);\ngritar(total);"
        self.assertEqual(salida(codigo), ["15"])

    def test_parametros_son_locales(self):
        codigo = "accion f(entero n) { n = 99; }\nsea entero n = 1;\nf(n);\ngritar(n);"
        self.assertEqual(salida(codigo), ["1"])

    def test_devolver_vacio(self):
        codigo = "accion f(entero n) { acaso n > 0 { devolver; } gritar(\"no\"); }\nf(1);\nf(0);"
        self.assertEqual(salida(codigo), ["no"])

    def test_funciones_predefinidas(self):
        codigo = ('gritar(raiz(16)); gritar(absoluto(-3)); gritar(longitud("hola")); gritar(aEntero(" 12 ") + 1);'
                  'gritar(aEntero(9.99)); gritar(aReal("2.5")); gritar(aCadena(cierto));')
        self.assertEqual(salida(codigo), ["4.0", "3", "4", "13", "9", "2.5", "cierto"])

    # ---- errores de ejecución
    def test_division_entre_cero(self):
        r = correr("sea entero d = 0;\ngritar(1);\ngritar(5 / d);")
        self.assertEqual(r.salida, ["1"])
        self.assertEqual(len(r.errores), 1)
        self.assertEqual(r.errores[0].fase, "Ejecución")
        self.assertEqual(r.errores[0].linea, 3)

    def test_modulo_entre_cero(self):
        r = correr("sea entero d = 0; gritar(5 % d);")
        self.assertIn("módulo", r.errores[0].mensaje)

    def test_raiz_negativa(self):
        r = correr("sea real x = -4.0; gritar(raiz(x));")
        self.assertIn("negativo", r.errores[0].mensaje)

    def test_conversion_invalida(self):
        r = correr('gritar(aEntero("abc"));')
        self.assertIn("convertir", r.errores[0].mensaje)

    def test_exponente_entero_negativo(self):
        r = correr("sea entero e = -1; gritar(2 ** e);")
        self.assertIn("exponente", r.errores[0].mensaje)

    def test_ciclo_infinito_se_detiene(self):
        r = correr("empujar cierto { }")
        self.assertIn("límite", r.errores[0].mensaje)

    def test_recursion_infinita_se_detiene(self):
        r = correr("accion f(entero n) -> entero { devolver f(n + 1); }\ngritar(f(0));")
        self.assertIn("desbordamiento", r.errores[0].mensaje)

    def test_codigo_invalido_no_se_ejecuta(self):
        r = correr('gritar("hola"); gritar(x);')
        self.assertFalse(r.ejecutado)
        self.assertEqual(r.salida, [])


class PruebasEjemplos(unittest.TestCase):
    def test_ejemplos_validos_se_ejecutan_sin_errores(self):
        for nombre in ("hola.cam", "sisifo.cam", "factorial.cam", "primos_fibonacci.cam", "textos.cam", "matematicas.cam"):
            with self.subTest(nombre):
                r = ejecutar(leer(nombre))
                self.assertEqual([str(e) for e in r.errores], [])
                self.assertTrue(r.ejecutado)
                self.assertTrue(r.salida)

    def test_salida_de_ejemplos_conocidos(self):
        self.assertEqual(ejecutar(leer("factorial.cam")).salida[10], "10! = 3628800")
        self.assertEqual(ejecutar(leer("primos_fibonacci.cam")).salida[1], "2 3 5 7 11 13 17 19 23 29 ")
        self.assertEqual(ejecutar(leer("hola.cam")).salida[0], "Hola, Sísifo!")

    def test_ejemplos_con_errores_los_detectan_todos(self):
        esperado = {
            "errores_lexicos.cam": ("Léxico", 6),
            "errores_sintacticos.cam": ("Sintáctico", 5),
            "errores_semanticos.cam": ("Semántico", 12),
        }
        for nombre, (fase, cantidad) in esperado.items():
            with self.subTest(nombre):
                r = ejecutar(leer(nombre))
                self.assertFalse(r.valido)
                self.assertEqual({e.fase for e in r.errores}, {fase})
                self.assertEqual(len(r.errores), cantidad)

    def test_ejemplo_de_error_de_ejecucion(self):
        r = ejecutar(leer("error_ejecucion.cam"))
        self.assertEqual(r.salida, ["10 / 2 = 5", "10 / 1 = 10"])
        self.assertEqual(r.errores[0].fase, "Ejecución")


if __name__ == "__main__":
    unittest.main()
