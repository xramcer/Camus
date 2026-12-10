import unittest

from camus.lexer import tokenizar


def tipos(codigo):
    tokens, errores = tokenizar(codigo)
    return [t[0] for t in tokens], errores


class PruebasLexer(unittest.TestCase):
    def test_declaracion_basica(self):
        t, e = tipos("sea entero x = 5;")
        self.assertEqual(t, ["SEA", "T_ENTERO", "ID", "IGUAL", "ENTERO", "PUNTO_COMA"])
        self.assertEqual(e, [])

    def test_palabras_reservadas(self):
        t, _ = tipos("roca acaso contrario empujar ciclo desde hasta paso rebelarse persistir accion devolver gritar")
        self.assertEqual(t, ["ROCA", "ACASO", "CONTRARIO", "EMPUJAR", "CICLO", "DESDE", "HASTA", "PASO",
                             "REBELARSE", "PERSISTIR", "ACCION", "DEVOLVER", "GRITAR"])

    def test_identificadores_con_acentos_y_guion_bajo(self):
        t, e = tipos("año _total precio2 ñandú")
        self.assertEqual(t, ["ID"] * 4)
        self.assertEqual(e, [])

    def test_operadores_largos_antes_que_cortos(self):
        t, _ = tipos("** * += + -= - -> /= / == = != ! <= < >= > && ||")
        self.assertEqual(t, ["POT", "POR", "MAS_IGUAL", "MAS", "MENOS_IGUAL", "MENOS", "FLECHA", "DIV_IGUAL",
                             "DIV", "IGUAL_IGUAL", "IGUAL", "DIFERENTE", "NO", "MENOR_IGUAL", "MENOR",
                             "MAYOR_IGUAL", "MAYOR", "Y", "O"])

    def test_numeros(self):
        tokens, e = tokenizar("42 3.14 0")
        self.assertEqual([(t[0], t[1]) for t in tokens], [("ENTERO", 42), ("REAL", 3.14), ("ENTERO", 0)])
        self.assertEqual(e, [])

    def test_cadena_con_escapes(self):
        tokens, e = tokenizar(r'"a\nb\t\"c\"\\"')
        self.assertEqual(tokens[0][1], 'a\nb\t"c"\\')
        self.assertEqual(e, [])

    def test_comentarios_se_ignoran_y_cuentan_lineas(self):
        tokens, e = tokenizar("// hola\n/* uno\ndos */\nx")
        self.assertEqual(len(tokens), 1)
        self.assertEqual(tokens[0][2], 4)      # la 'x' está en la línea 4
        self.assertEqual(e, [])

    def test_posicion_linea_y_columna(self):
        tokens, _ = tokenizar("sea entero\n   x")
        self.assertEqual((tokens[2][2], tokens[2][3]), (2, 4))

    def test_caracter_no_reconocido(self):
        _, e = tipos("x @ y")
        self.assertEqual(len(e), 1)
        self.assertIn("no reconocido", e[0].mensaje)
        self.assertEqual((e[0].linea, e[0].columna), (1, 3))

    def test_numero_real_incompleto(self):
        _, e = tipos("sea real x = 3.;")
        self.assertEqual(len(e), 1)
        self.assertIn("real incompleto", e[0].mensaje)

    def test_identificador_que_empieza_con_digito(self):
        _, e = tipos("2cosas")
        self.assertEqual(len(e), 1)
        self.assertIn("identificador inválido", e[0].mensaje)

    def test_cadena_sin_cerrar(self):
        _, e = tipos('gritar("hola);')
        self.assertEqual(len(e), 1)
        self.assertIn("sin comilla de cierre", e[0].mensaje)

    def test_comentario_sin_cerrar(self):
        _, e = tipos("x /* abierto")
        self.assertEqual(len(e), 1)
        self.assertIn("sin cerrar", e[0].mensaje)

    def test_escape_invalido(self):
        _, e = tipos(r'"a\qb"')
        self.assertEqual(len(e), 1)
        self.assertIn("escape", e[0].mensaje)

    def test_varios_errores_en_una_pasada(self):
        _, e = tipos("@ # $")
        self.assertEqual(len(e), 3)


if __name__ == "__main__":
    unittest.main()
