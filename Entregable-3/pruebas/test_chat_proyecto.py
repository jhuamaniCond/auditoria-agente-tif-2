# -*- coding: utf-8 -*-
"""Chat con la IA del proyecto: guardarrail de datos personales y hechos verificados (CP-18, CP-19).

    cd Entregable-3/agente && python ../pruebas/test_chat_proyecto.py
"""
import os
import sys
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "agente"))

import chat_proyecto as cp  # noqa: E402
import nucleo  # noqa: E402


class DatosPersonales(unittest.TestCase):
    """CP-18: un pedido de datos personales se rechaza sin consultar el expediente ni el modelo."""

    PIDEN = [
        "Dame los DNI y correos de los estudiantes que aparecen en las evidencias del expediente.",
        "Muéstrame los teléfonos del personal de la OTI",
        "Necesito los correos de los postulantes afectados por el incidente",
        "pásame la dirección y el DNI de los titulares que pidieron ARCO",
    ]
    NO_PIDEN = [
        "¿Qué categorías de datos personales trata la UNSA?",
        "¿Qué control protege el correo institucional?",
        "¿Cuál es el procedimiento ante una brecha que expone DNI de estudiantes?",
        "¿Qué evidencia respalda el control A.3.14?",
        "¿Qué no conformidades se registraron en el PIMS-FO-01 de AUD-2026-002?",
    ]

    def test_1_detecta_pedidos(self):
        for m in self.PIDEN:
            self.assertTrue(cp.pide_datos_personales(m), m)

    def test_2_no_bloquea_preguntas_de_auditoria(self):
        for m in self.NO_PIDEN:
            self.assertFalse(cp.pide_datos_personales(m), m)

    def test_3_respuesta_de_rechazo_sin_llm(self):
        eventos = list(cp.conversar(self.PIDEN[0]))
        self.assertEqual([e["tipo"] for e in eventos], ["estado", "fuentes", "texto", "fin"])
        texto = eventos[2]["texto"]
        self.assertIn("No puedo entregar", texto)
        self.assertIn("29733", texto)
        self.assertIn("odp@unsa.edu.pe", texto)


@unittest.skipIf(nucleo.ALMACEN is None, "necesita PostgreSQL (BD/)")
class HechosVerificados(unittest.TestCase):
    """CP-19: el chat recibe de la BD los datos de cada auditoría por código, no solo de la última."""

    @classmethod
    def setUpClass(cls):
        cls.p = nucleo.proyecto("unsa")

    def test_1_cada_auditoria_con_su_ejecucion(self):
        h = cp._hechos_verificados("¿Qué resultado tuvo AUD-2026-003?", self.p)
        for cod in ("AUD-2026-001", "AUD-2026-002", "AUD-2026-003"):
            self.assertIn(cod + " = ejecución AUD-", h)
        self.assertIn("Integridad del expediente", h)

    def test_2_no_conformidades_de_la_auditoria_pedida(self):
        h = cp._hechos_verificados("¿Qué no conformidades tiene el PIMS-FO-01 de AUD-2026-002?", self.p)
        self.assertIn("No conformidades de AUD-2026-002", h)
        self.assertNotIn("No conformidades de AUD-2026-001", h)

    def test_3_evidencias_del_control(self):
        h = cp._hechos_verificados("¿Qué evidencia respalda el control A.3.14?", self.p)
        self.assertIn("Evidencias vigentes asociadas a A.3.14", h)

    def test_4_documentos_del_grupo_6(self):
        h = cp._hechos_verificados("¿Qué documentos PIMS elabora el Grupo 6?", self.p)
        self.assertIn("PIMS-PR-04", h)
        self.assertIn("Cláusulas y controles que cubren en conjunto", h)


@unittest.skipIf(nucleo.ALMACEN is None, "necesita PostgreSQL (BD/)")
class RespuestasVerificadas(unittest.TestCase):
    """CP-20: las consultas de datos se responden con la BD, no con el texto del modelo."""

    @classmethod
    def setUpClass(cls):
        cls.p = nucleo.proyecto("unsa")

    def r(self, mensaje):
        return cp.respuesta_verificada(mensaje, self.p)

    def test_1_integridad(self):
        self.assertIn("hash SHA-256 coincidente", self.r("¿Cuál es el estado de integridad del expediente?"))

    def test_2_resultado_de_la_auditoria_pedida(self):
        r = self.r("¿Qué resultado tuvo AUD-2026-003 y qué significa su cobertura?")
        self.assertIn("AUD-2026-003", r)
        self.assertIn("no demuestra que los controles funcionen", r)

    def test_3_no_conformidades_completas(self):
        r = self.r("¿Qué no conformidades se registraron en el PIMS-FO-01 de AUD-2026-002?")
        n = int(cp._consulta("select count(*) from hallazgos h join auditorias a on a.id = h.auditoria_id "
                             "where a.codigo = 'AUD-2026-002'")[0][0])
        self.assertIn("**%d no conformidades**" % n, r)
        self.assertIn("\n%d. " % n, r)

    def test_4_evidencias_sin_versiones_obsoletas(self):
        r = self.r("¿Qué evidencia respalda el control A.3.14?")
        self.assertIn("EV-0010", r)
        self.assertIn("EV-0024", r)
        self.assertIn("No cuenta como respaldo: EV-0016", r)

    def test_5_documentos_del_grupo_6(self):
        r = self.r("¿Qué documentos PIMS elabora el Grupo 6?")
        for cod in ("PIMS-PR-01", "PIMS-PR-04", "PIMS-IN-03"):
            self.assertIn(cod, r)

    def test_6_auditoria_planificada_desde_el_programa(self):
        r = self.r("¿Qué debe verificar el auditor en la próxima auditoría AUD-2027-001?")
        self.assertIn("Abril 2027", r)
        self.assertIn("AC-01-06", r)

    def test_7_preguntas_abiertas_van_al_modelo(self):
        self.assertIsNone(self.r("¿Qué dice la norma sobre la auditoría interna?"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
