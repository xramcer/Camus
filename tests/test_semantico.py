import unittest

from camus.compilador import analizar


def mensajes(codigo):
    r = analizar(codigo)
    return [e.mensaje for e in r.errores]


def valido(codigo):
    return analizar(codigo).valido


class PruebasSemantico(unittest.TestCase):
    def test_programa_correcto(self):
        self.assertTrue(valido("sea entero x = 1; sea real y = x; gritar(x + y);"))

    def test_variable_no_declarada(self):
        m = mensajes("gritar(x);")
        self.assertEqual(len(m), 1)
        self.assertIn("no ha sido declarada", m[0])

    def test_redeclaracion_en_el_mismo_ambito(self):
        m = mensajes("sea entero x = 1; sea entero x = 2;")
        self.assertIn("ya fue declarado", m[0])

    def test_sombreado_en_bloque_interno_es_valido(self):
        self.assertTrue(valido("sea entero x = 1; acaso cierto { sea entero x = 2; gritar(x); }"))

    def test_variable_de_bloque_no_sale_del_bloque(self):
        m = mensajes("acaso cierto { sea entero z = 1; } gritar(z);")
        self.assertIn("'z'", m[0])

    def test_usar_variable_en_su_propio_inicializador(self):
        self.assertIn("no ha sido declarada", mensajes("sea entero x = x + 1;")[0])

    def test_tipos_incompatibles_en_declaracion(self):
        self.assertIn("no se puede asignar", mensajes('sea entero x = "hola";')[0])

    def test_entero_se_puede_guardar_en_real_pero_no_al_reves(self):
        self.assertTrue(valido("sea real r = 3;"))
        self.assertFalse(valido("sea entero n = 3.5;"))

    def test_constante_no_se_modifica(self):
        m = mensajes("roca entero K = 1; K = 2;")
        self.assertIn("solo lectura", m[0])

    def test_variable_del_ciclo_es_de_solo_lectura(self):
        self.assertFalse(valido("ciclo i desde 1 hasta 3 { i = 5; }"))

    def test_condicion_debe_ser_logica(self):
        self.assertIn("logico", mensajes("acaso 1 { }")[0])
        self.assertIn("logico", mensajes("empujar 1 + 1 { }")[0])

    def test_operadores_y_tipos(self):
        self.assertTrue(valido('gritar("a" + 1); gritar(1 + 2.5); gritar("a" < "b");'))
        self.assertFalse(valido("gritar(cierto + 1);"))
        self.assertFalse(valido("gritar(1 && 2);"))
        self.assertFalse(valido("gritar(!5);"))
        self.assertFalse(valido("gritar(5.0 % 2);"))
        self.assertFalse(valido('gritar(1 == "1");'))

    def test_division_entre_cero_literal(self):
        self.assertIn("división entre cero", mensajes("gritar(5 / 0);")[0])

    def test_ciclo_requiere_enteros(self):
        self.assertFalse(valido("ciclo i desde 1.5 hasta 3 { }"))
        self.assertFalse(valido("ciclo i desde 1 hasta 3 paso 0 { }"))

    def test_rebelarse_y_persistir_solo_en_ciclos(self):
        self.assertFalse(valido("rebelarse;"))
        self.assertFalse(valido("persistir;"))
        self.assertTrue(valido("empujar cierto { rebelarse; }"))
        self.assertTrue(valido("ciclo i desde 1 hasta 2 { acaso cierto { persistir; } }"))

    def test_rebelarse_dentro_de_accion_dentro_de_ciclo_no_vale(self):
        # una acción se declara en el nivel principal, así que no puede heredar el ciclo
        self.assertFalse(valido("accion f() { rebelarse; }"))

    def test_devolver_fuera_de_accion(self):
        self.assertFalse(valido("devolver 1;"))

    def test_accion_debe_devolver_en_todos_los_caminos(self):
        self.assertFalse(valido("accion f(entero n) -> entero { acaso n > 0 { devolver 1; } }"))
        self.assertTrue(valido("accion f(entero n) -> entero { acaso n > 0 { devolver 1; } contrario { devolver 2; } }"))

    def test_tipo_de_retorno(self):
        self.assertFalse(valido('accion f() -> entero { devolver "x"; }'))
        self.assertFalse(valido("accion f() { devolver 1; }"))
        self.assertFalse(valido("accion f() -> entero { devolver; }"))
        self.assertTrue(valido("accion f() -> real { devolver 1; }"))

    def test_llamadas(self):
        base = "accion f(entero a, cadena b) -> entero { devolver a; }\n"
        self.assertTrue(valido(base + 'sea entero r = f(1, "x");'))
        self.assertIn("espera 2", mensajes(base + "sea entero r = f(1);")[0])
        self.assertIn("argumento 2", mensajes(base + "sea entero r = f(1, 2);")[0])
        self.assertIn("no ha sido declarada", mensajes("g();")[0])

    def test_accion_sin_valor_no_se_usa_en_expresion(self):
        m = mensajes("accion f() { }\nsea entero x = f();")
        self.assertIn("no devuelve ningún valor", m[0])

    def test_las_acciones_se_conocen_antes_de_declararse(self):
        self.assertTrue(valido("gritar(doble(2));\naccion doble(entero n) -> entero { devolver n * 2; }"))

    def test_acciones_anidadas_no_se_permiten(self):
        self.assertFalse(valido("accion f() { accion g() { } }"))

    def test_funciones_predefinidas(self):
        self.assertTrue(valido('gritar(raiz(9)); gritar(absoluto(-1)); gritar(longitud("abc")); '
                               'gritar(aEntero("4")); gritar(aReal(2)); gritar(aCadena(cierto));'))
        self.assertFalse(valido('gritar(raiz("x"));'))
        self.assertFalse(valido("gritar(longitud(5));"))
        self.assertFalse(valido("accion raiz() { }"))

    def test_asignaciones_compuestas(self):
        self.assertTrue(valido('sea cadena s = ""; s += 1; sea real r = 1.0; r += 2; sea entero n = 1; n *= 3;'))
        self.assertFalse(valido("sea entero n = 1; n += 1.5;"))
        self.assertFalse(valido('sea entero n = 1; n -= "a";'))
        self.assertFalse(valido("sea entero n = 1; n /= 0;"))

    def test_no_se_reportan_errores_en_cascada(self):
        # 'x' no existe: solo debe reportarse una vez, no por cada operación que la usa
        self.assertEqual(len(mensajes("sea entero y = (x + 1) * 2 - x;")), 2)

    def test_tabla_de_simbolos(self):
        r = analizar("roca entero K = 1;\naccion f(entero a) -> entero { devolver a; }")
        nombres = [(s.nombre, s.categoria, s.tipo) for s in r.simbolos]
        self.assertIn(("K", "constante", "entero"), nombres)
        self.assertIn(("f", "accion", "entero"), nombres)
        self.assertIn(("a", "parametro", "entero"), nombres)


if __name__ == "__main__":
    unittest.main()
