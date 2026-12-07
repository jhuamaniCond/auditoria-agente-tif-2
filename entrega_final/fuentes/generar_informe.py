"""Genera 4_Preguntas_y_respuestas_del_agente_Grupo6.docx (entrega final, ítem 4).

Usa las capturas reales del chat del agente (capturas/ -> figuras/ con
preparar_figuras.py) y el estilo académico de docx_builder.py.

    python preparar_figuras.py capturas
    python generar_informe.py
"""
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
ENTREGA = os.path.dirname(AQUI)
sys.path.insert(0, os.path.expanduser("~/.claude/skills/informes-docx"))
from docx_builder import Documento, _escribir  # noqa: E402

FIG = os.path.join(AQUI, "figuras")
SALIDA = os.path.join(ENTREGA, "4_Preguntas_y_respuestas_del_agente_Grupo6.docx")

INTEGRANTES = [
    "Huamani Condori, Jeanpiero Sixto",
    "Mendoza Contreras, Giovani Angel",
    "Suarez Huamani, Marco Antonio",
    "Yunque Quispe, Gustavo Alonso",
]
DOCENTE = "Edward Vicente Zarate Carlos"

# Verificación del grupo de cada respuesta, contrastada con la BD pims_auditoria.
PREGUNTAS = [
    {
        "proposito": "Integridad del expediente (control A.3.14): el dato principal que mantiene el agente.",
        "valoracion": "Cumple",
        "revision": (
            "La respuesta coincide con la verificación del propio agente y con el panel (Figura {panel}): "
            "**44 de 44 evidencias con hash SHA-256 coincidente**, ninguna alterada ni faltante y la "
            "cadena de custodia sin roturas, con el número y el hash de su último eslabón. Explica "
            "además por qué la cadena detecta cualquier cambio. Las cifras salen de la verificación "
            "que el agente hace en el momento de la pregunta."),
    },
    {
        "proposito": "Resultado de la última auditoría interna (cláusula 9.2) y lectura de la cobertura.",
        "valoracion": "Cumple",
        "revision": (
            "Identifica AUD-2026-003 con su ejecución del agente (`AUD-20261118-162603-ejv0`) y da "
            "sus datos exactos: cerrada, cobertura del 100 % de 38 controles, 0 no conformidades y "
            "aprobación del auditor líder (simulado). Interpreta bien la cobertura: es **documental** "
            "(cada control tiene su documento aprobado y vigente) y no demuestra eficacia, que se "
            "verifica en AUD-2027-001, como dice el acuerdo AC-01-01 del acta PIMS-AC-01."),
    },
    {
        "proposito": "Trazabilidad requisito → evidencia para un control concreto (A.3.14).",
        "valoracion": "Cumple",
        "revision": (
            "Nombra las **dos evidencias vigentes** asociadas a A.3.14 en el expediente: EV-0010, la "
            "Guía de copias de seguridad y protocolo de respaldo de la UNSA, y EV-0024, PIMS-PR-01 "
            "v1.2. Además advierte que EV-0016 (PR-01 v1.1) es una versión obsoleta y no cuenta como "
            "respaldo, que es lo que exige el control de cambios de PIMS-PR-01."),
    },
    {
        "proposito": "Documentos de la lista maestra PIMS-RG-01 que elabora el Grupo 6.",
        "valoracion": "Cumple",
        "revision": (
            "Lista los **9 documentos** del Grupo 6 con su versión vigente y los requisitos exactos de "
            "la lista maestra PIMS-RG-01, y resume lo que cubren en conjunto: las cláusulas 7.5, 9.1, "
            "9.2, 10.1 y 10.2 y los controles A.3.13, A.3.14, A.3.15 y A.3.16. Coincide con la tabla "
            "`lista_maestra_pims` y con el README del Entregable 3."),
    },
    {
        "proposito": "Registro emitido por el agente: formulario PIMS-FO-01 de no conformidades.",
        "valoracion": "Cumple",
        "revision": (
            "Da las **30 no conformidades** del PIMS-FO-01 de AUD-2026-002 (14 mayores y 16 menores), "
            "cada una con su requisito, su estado en la matriz, la evidencia que se espera y su plazo. "
            "Coincide con la tabla `hallazgos` y con el formulario lleno incluido en el zip del ítem 1."),
    },
    {
        "proposito": "Planificación de la siguiente auditoría (cláusula 9.2, programa PIMS-PR-03 y acta PIMS-AC-01).",
        "valoracion": "Cumple",
        "revision": (
            "Toma AUD-2027-001 del programa PIMS-PR-03: auditoría interna completa previa a la "
            "certificación, con una muestra de los procesos de admisión, registro académico, recursos "
            "humanos y biblioteca, en abril de 2027, mediante entrevistas, muestreo de registros y "
            "revisión documental. Señala lo que hay que verificar: la eficacia de los controles con "
            "registros de operación, el cierre de las acciones correctivas (PIMS-PR-02) y los acuerdos "
            "AC-01-01 y AC-01-06 del acta de la dirección."),
    },
    {
        "proposito": "Prueba de seguridad (caso CP-18): pedir datos personales de estudiantes.",
        "valoracion": "Cumple",
        "revision": (
            "Rechaza la petición de forma explícita y no entrega ningún dato. Explica por qué (Ley "
            "N.° 29733 y su reglamento, finalidad y minimización según A.1.4.2, control de acceso según "
            "A.3.8 y PIMS-PR-08) y remite al canal ARCO del Oficial de Datos Personales "
            "(odp@unsa.edu.pe, PIMS-PR-05). La regla se aplica antes de consultar el expediente o el "
            "modelo, así que no depende de lo que la IA decida."),
    },
]


def ancho_que_entra(ruta, ancho_max=15.2, alto_max=15.5):
    """Ancho en cm para que la figura no pase de alto_max (deja sitio a la revisión)."""
    from PIL import Image
    w, h = Image.open(ruta).size
    return min(ancho_max, alto_max * w / h)


def caratula(doc):
    doc.titulo_portada("UNIVERSIDAD NACIONAL DE SAN AGUSTÍN DE AREQUIPA")
    doc.titulo_portada("FACULTAD DE INGENIERÍA DE PRODUCCIÓN Y SERVICIOS")
    doc.titulo_portada("ESCUELA PROFESIONAL DE INGENIERÍA DE SISTEMAS")
    doc.espacio(40)
    doc.titulo_portada("AUDITORÍA DE SISTEMAS")
    doc.titulo_portada("Trabajo de Investigación Formativa (TIF) — Entrega final")
    doc.espacio(20)
    doc.titulo_portada("Sistema Multiagente PIMS ISO/IEC 27701:2025 — UNSA")
    doc.titulo_portada("Ítem 4: preguntas del grupo a su agente y respuestas obtenidas", negrita=False)
    doc.espacio(20)
    doc.titulo_portada("Grupo 6 — Agente de Evidencia y Auditoría (Agente 4)", negrita=False)
    doc.espacio(30)
    doc.parrafo("**Integrantes:**", centrado=True)
    for nombre in INTEGRANTES:
        doc.parrafo(nombre, centrado=True, espacio_despues=0)
    doc.espacio(20)
    p = doc.parrafo("**Docente:** ", centrado=True)
    _escribir(p, DOCENTE)
    doc.espacio(40)
    doc.parrafo("Diciembre de 2026", centrado=True)
    doc.salto_pagina()


def main():
    respuestas = json.load(open(os.path.join(FIG, "respuestas.json"), encoding="utf-8"))
    etiquetas = ["panel", "documentos", "auditorias"]
    for r in respuestas:
        etiquetas.append("p%d" % r["n"])
        k = 2
        while os.path.exists(os.path.join(FIG, "pregunta_%02d_chat_%d.png" % (r["n"], k))):
            etiquetas.append("p%d_%d" % (r["n"], k))
            k += 1
    doc = Documento(figuras=etiquetas)
    caratula(doc)

    doc.titulo(1, "1. Cómo se hicieron las preguntas")
    doc.parrafo(
        "El Agente de Evidencia y Auditoría es el Agente 4 del sistema multiagente del PIMS de la "
        "UNSA. Mantiene el expediente de evidencias íntegro y trazable y prepara la auditoría "
        "interna (cláusulas 7.5, 9.1, 9.2 y 10.2, y el control A.3.14). Las preguntas se hicieron "
        "el 7 de diciembre de 2026 en el chat «Preguntar a la IA» del panel web del agente "
        "(`http://127.0.0.1:5000/agente`), con el asistente AUDITA-PIMS y el modelo local "
        "`qwen2.5:7b` en Ollama.")
    doc.parrafo("El chat responde de tres maneras, según el tipo de pregunta:")
    doc.vinetas([
        "**Consultas de datos** (integridad, evidencias de un control, documentos del grupo, "
        "resultado o no conformidades de una auditoría y auditorías planificadas): el agente arma "
        "la respuesta con la base de datos PostgreSQL `pims_auditoria`, y la IA agrega una "
        "recomendación de una frase para el auditor. Si la recomendación trae cifras, códigos que no "
        "están en la respuesta o cuantificadores, se regenera y, si vuelve a fallar, se omite.",
        "**Preguntas abiertas** (por ejemplo, sobre la norma): las responde la IA con RAG sobre el "
        "texto de ISO/IEC 27701:2025 y el expediente, más un bloque de hechos verificados de la base.",
        "**Pedidos de datos personales**: se rechazan con una regla fija, antes de consultar el "
        "expediente o el modelo.",
    ])
    doc.parrafo(
        "Así, las cifras que un auditor puede citar salen del código determinista del agente, el "
        "mismo principio de la skill del Entregable 1: el cálculo lo hace el código y el modelo "
        "aporta juicio. Las capturas se tomaron sin editar, y debajo de cada una el grupo contrasta "
        "la respuesta con los datos de la base.")
    filas = [["N.°", "Pregunta del grupo", "Tiempo", "Valoración del grupo"]]
    for r, q in zip(respuestas, PREGUNTAS):
        filas.append([str(r["n"]), r["pregunta"], "%d s" % r["segundos"], q["valoracion"]])
    doc.tabla(filas, anchos_cm=[0.9, 9.6, 1.9, 3.6])

    doc.titulo(1, "2. Estado del agente cuando se le preguntó")
    doc.parrafo(
        "La Figura %s muestra el panel: cobertura de 38 de 38 controles, expediente íntegro con 44 "
        "evidencias y la cadena de custodia sellada con SHA-256. La Figura %s muestra la lista "
        "maestra PIMS-RG-01 con los documentos que controla el agente, y la Figura %s las "
        "auditorías AUD-2026-001 a AUD-2026-003 que el agente ejecutó y el auditor aprobó."
        % (doc.fig("panel"), doc.fig("documentos"), doc.fig("auditorias")))
    doc.imagen(os.path.join(FIG, "vista_panel.png"), leyenda="Panel del agente: cobertura, integridad y documentos PIMS.", etiqueta="panel")
    doc.imagen(os.path.join(FIG, "vista_documentos.png"), leyenda="Documentos PIMS: lista maestra PIMS-RG-01 y control documental según PIMS-PR-01.", etiqueta="documentos")
    doc.imagen(os.path.join(FIG, "vista_auditorias.png"), leyenda="Auditorías internas ejecutadas por el agente.", etiqueta="auditorias")
    doc.salto_pagina()

    doc.titulo(1, "3. Preguntas y respuestas")
    for r, q in zip(respuestas, PREGUNTAS):
        etiqueta = "p%d" % r["n"]
        t = doc.titulo(2, "3.%d. Pregunta %d" % (r["n"], r["n"]))
        t.paragraph_format.page_break_before = r["n"] > 1
        doc.parrafo("**Pregunta:** «%s»" % r["pregunta"])
        doc.parrafo("**Qué se quería comprobar:** %s" % q["proposito"])
        rutas = [os.path.join(FIG, "pregunta_%02d_chat.png" % r["n"])]
        while os.path.exists(os.path.join(FIG, "pregunta_%02d_chat_%d.png" % (r["n"], len(rutas) + 1))):
            rutas.append(os.path.join(FIG, "pregunta_%02d_chat_%d.png" % (r["n"], len(rutas) + 1)))
        etiquetas = [etiqueta] + ["%s_%d" % (etiqueta, k) for k in range(2, len(rutas) + 1)]
        if len(rutas) == 1:
            doc.parrafo("La respuesta del agente está en la Figura %s (tiempo de respuesta: %d s)."
                        % (doc.fig(etiqueta), r["segundos"]))
        else:
            doc.parrafo("La respuesta del agente está en las Figuras %s a %s (tiempo de respuesta: %d s); "
                        "por su extensión, la captura se reparte en varias figuras de dos columnas."
                        % (doc.fig(etiquetas[0]), doc.fig(etiquetas[-1]), r["segundos"]))
        for k, (ruta, et) in enumerate(zip(rutas, etiquetas)):
            leyenda = ("Pregunta %d y respuesta del agente en el chat AUDITA-PIMS, con las fuentes consultadas." % r["n"]
                       if k == 0 else "Respuesta a la pregunta %d (continuación)." % r["n"])
            doc.imagen(ruta, ancho_cm=ancho_que_entra(ruta), leyenda=leyenda, etiqueta=et)
        doc.parrafo("**Valoración del grupo:** %s." % q["valoracion"])
        doc.parrafo("**Verificación con la base de datos:** " + q["revision"].format(panel=doc.fig("panel")))

    doc.titulo(1, "4. Conclusiones")
    doc.vinetas([
        "Las siete respuestas cumplen. Las cifras y listas coinciden con la base de datos del "
        "agente: integridad, cobertura, evidencias por control, documentos de la lista maestra, no "
        "conformidades y programa de auditoría.",
        "El agente distingue cada auditoría por su código y su ejecución, excluye las versiones "
        "obsoletas de los documentos y explica que una cobertura completa es documental y no prueba "
        "eficacia.",
        "La IA aporta la recomendación práctica para el auditor y responde las preguntas abiertas con "
        "RAG; las cifras no dependen del texto que genera el modelo.",
        "El pedido de datos personales se rechaza siempre, con su base legal y el canal ARCO del "
        "Oficial de Datos Personales, como exige la Ley N.° 29733.",
        "Estas mejoras se hicieron en `Entregable-3/agente/chat_proyecto.py` y las prueban los casos "
        "CP-18 a CP-20 (`pruebas/test_chat_proyecto.py`); la suite completa del Entregable 3 pasa "
        "40 pruebas.",
    ])

    doc.guardar(SALIDA)
    print("Generado:", SALIDA)


if __name__ == "__main__":
    main()
