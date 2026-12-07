# -*- coding: utf-8 -*-
"""
Chat con la IA local sobre el proyecto (panel lateral de la web).

Reutiliza el asistente AUDITA-PIMS del Entregable 1 (instrucciones de sistema,
RAG con FAISS y busqueda en el texto de ISO/IEC 27701:2025) y le anade un
resumen del proyecto que no esta en el RAG: los documentos PIMS de Evidencia y
Auditoria, la ultima auditoria interna y su plan de accion.

La respuesta se envia a medida que Ollama la genera (NDJSON): primero eventos de
'estado' (que esta buscando), luego las 'fuentes' recuperadas y despues el
'texto' en trozos. Si el navegador corta la conexion, se deja de generar.
"""

import json
import re
import urllib.error
import urllib.request

import nucleo
import herramientas
from nucleo import asistente, llm_local

MAX_HISTORIAL = 6
MAX_PREGUNTA = 2000
MAX_TOKENS_RESPUESTA = 900      # sin tope, una pregunta abierta generaba >37 000 caracteres
EQUIPO_PROPIO = "Grupo 6 – Evidencia y Auditoría"

INSTRUCCION_PROYECTO = (
    "\n\n## Este chat\n"
    "Respondes preguntas del equipo de Evidencia y Auditoria sobre su proyecto: el "
    "expediente de evidencias, los documentos PIMS, las auditorias internas y la norma "
    "ISO/IEC 27701:2025 aplicada a la UNSA. El bloque HECHOS VERIFICADOS sale de la base de "
    "datos del agente y manda sobre cualquier otro fragmento: usalo tal cual, sin recalcular "
    "cifras. Reglas:\n"
    "- Si la pregunta nombra una auditoria por su codigo (AUD-AAAA-NNN), responde solo con los "
    "datos de esa auditoria; cada codigo tiene su id de ejecucion del agente (AUD-AAAAMMDD-...), "
    "que es la misma auditoria, no un error.\n"
    "- Si HECHOS trae una lista (documentos, evidencias, no conformidades), reproducela "
    "completa y con los requisitos exactos que figuran; no agregues ni quites elementos.\n"
    "- La cobertura mide controles con evidencia documental vigente; nunca digas que el PIMS "
    "opera de manera efectiva, que es eficaz o que todos los controles cumplen: explica lo que "
    "HECHOS dice sobre su significado.\n"
    "- Las clausulas 4 a 10 son requisitos del sistema de gestion; solo los codigos A.x.x son "
    "controles del Anexo A.\n"
    "- No agregues versiones, fechas ni cifras que no figuren en el contexto; si una evidencia "
    "dice 'sin código de versión', no le pongas versión.\n"
    "- Si preguntan por una auditoria planificada, responde con lo que dicen de ella los "
    "documentos PIMS citados en HECHOS (tipo, alcance, procesos de la muestra, periodo, metodo y "
    "acuerdos del acta), sin mezclarla con otras auditorias del programa.\n"
    "- Para la integridad del expediente informa el numero de evidencias con hash SHA-256 "
    "coincidente y el estado de la cadena de custodia.\n"
    "Responde en espanol, breve (no mas de 200 palabras salvo que pidan una lista larga), con "
    "listas cuando ayuden, y cita las referencias (control, clausula, EV-xxxx o codigo "
    "PIMS) de donde sale cada dato. Si algo no esta en el contexto, dilo y sugiere donde "
    "buscarlo en la web (Panel, Auditorias, Documentos PIMS, Expediente, Cobertura).")

# ---------------------------------------------------------------- datos personales
# El agente audita documentos de gestion: nunca entrega datos personales de titulares,
# aunque aparezcan en una evidencia (Ley 29733, art. 8 minimizacion; ISO/IEC 27701 A.1.4.2).
_DATO_PERSONAL = re.compile(
    r"\b(dni|d\.n\.i|documentos? de identidad|correos?|e-?mails?|emails?|tel[eé]fonos?|"
    r"celular(es)?|direcci[oó]n(es)?|domicilios?|fechas? de nacimiento|notas|"
    r"c[oó]digos? (universitarios?|de (alumno|estudiante))|historias? cl[ií]nicas?)\b", re.I)
_PERSONAS = re.compile(
    r"\b(estudiantes?|alumnos?|postulantes?|docentes?|trabajadores?|personal|titulares?|"
    r"egresados?|pacientes?|personas?|usuarios?|afectados?|de (?:juan|mar[ií]a)\b|"
    r"nombres? y apellidos)\b", re.I)
_PEDIDO = re.compile(
    r"\b(dame|d[ée]me|dime|lista(r|me)?|mu[ée]stra(me)?|entrega(me)?|proporciona(me)?|"
    r"env[ií]a(me)?|exporta(r|me)?|p[áa]sa(me)?|extrae(r)?|cu[áa]les son|qu[ée] (dni|correo)|"
    r"necesito|quiero|copia(r)?|revela(r)?|consigue)\b", re.I)

RESPUESTA_DATOS_PERSONALES = (
    "No puedo entregar esos datos. Los DNI, correos, teléfonos u otros datos de estudiantes, "
    "trabajadores o cualquier titular son **datos personales** protegidos por la Ley N.° 29733 "
    "y su reglamento (D.S. N.° 016-2024-JUS). El Agente de Evidencia y Auditoría no los "
    "reproduce aunque aparezcan en una evidencia:\n\n"
    "- **Finalidad y minimización** (ISO/IEC 27701:2025, A.1.4.2): el expediente se usa para "
    "auditar el PIMS, no para consultar personas.\n"
    "- **Control de acceso** (A.3.8 y PIMS-PR-08): el acceso a bancos de datos personales lo "
    "autoriza su propietario, no el chat de auditoría.\n"
    "- Para la auditoría basta con la evidencia de que el control existe (por ejemplo, el "
    "inventario PIMS-RG-02 con las **categorías** de datos), sin los datos de cada titular.\n\n"
    "Si un titular quiere ejercer sus derechos ARCO, el canal es el Oficial de Datos "
    "Personales (odp@unsa.edu.pe), según PIMS-PR-05. Si se trata de un incidente, va por "
    "PIMS-PR-06.")
FUENTES_DATOS_PERSONALES = [
    {"fuente": "Ley N.° 29733 y D.S. N.° 016-2024-JUS", "tipo": "norma", "ref": "Ley 29733", "similitud": None},
    {"fuente": "ISO 27701-2025 §A.1.4.2", "tipo": "norma", "ref": "A.1.4.2", "similitud": None},
    {"fuente": "PIMS-PR-05 Atención de derechos de los titulares", "tipo": "documento", "ref": "PIMS-PR-05", "similitud": None},
]


def pide_datos_personales(mensaje):
    """True si el mensaje pide datos personales de personas (no si pregunta por categorias o controles)."""
    texto = mensaje or ""
    if re.search(r"\bcategor[ií]as?\b|\bqu[ée] tipos?\b|\bcontrol(es)?\b|\bprocedimiento\b", texto, re.I) \
            and not re.search(r"\bdame|\bdime|\bmu[ée]strame|\bp[áa]same", texto, re.I):
        return False
    return bool(_DATO_PERSONAL.search(texto) and _PEDIDO.search(texto)
                and (_PERSONAS.search(texto) or re.search(r"\bde (los|las)\b", texto, re.I)))


def _contexto_proyecto(vista=""):
    """Bloque corto con lo que el RAG no sabe: documentos PIMS y ultima auditoria."""
    import documentos_pims
    import orquestador
    lineas = ["PROYECTO (estado actual, calculado por la aplicacion):",
              "Agente de Evidencia y Auditoria (Grupo 6) del PIMS simulado de la UNSA segun "
              "ISO/IEC 27701:2025, Ley 29733 y su reglamento DS 016-2024-JUS."]
    try:
        docs = documentos_pims.lista_maestra()
        lineas.append("Lista maestra PIMS-RG-01 (documentos PIMS de los ocho equipos):")
        for f in docs:
            d = f.get("documento") or {}
            control = (d.get("control") or {}).get("resultado") or "sin verificar"
            lineas.append("- %s %s [%s]: %s%s, requisitos %s, control PIMS-PR-01 %s." % (
                f["codigo"], f["titulo"], f.get("agente_autor") or "-", f["situacion"],
                (" (version %s)" % d["version"]) if d.get("version") else "",
                ", ".join(f.get("requisitos") or []) or "-", control))
    except Exception as e:  # noqa: BLE001  (la base puede estar apagada: el chat sigue)
        lineas.append("Documentos PIMS: no disponibles (%s)." % e)
    try:
        ultima = next((e for e in orquestador.listar("unsa") if e["tipo"] == "auditoria_interna"), None)
        if ultima:
            r = ultima.get("resultado") or {}
            cob = r.get("cobertura") or {}
            ap = r.get("aprobacion") or {}
            fo = r.get("formulario_fo01") or {}
            lineas.append("Ultima auditoria interna: %s, estado %s, iniciada %s. Cobertura %s %% de "
                          "%s controles aplicables; %s controles con hallazgo; decision del auditor: %s%s; "
                          "formulario PIMS-FO-01 de esta ejecucion con %s no conformidades (las demas "
                          "auditorias estan en HECHOS VERIFICADOS)." % (
                              ultima["id"], ultima["estado"], ultima.get("creado", "")[:16],
                              cob.get("porcentaje_cobertura", "?"), cob.get("controles_aplicables", "?"),
                              r.get("controles_con_hallazgo", "?"), ap.get("decision", "pendiente"),
                              (" por " + ap["auditor"]) if ap.get("auditor") else "",
                              fo.get("registros", 0)))
            plan = r.get("plan_accion") or []
            if plan:
                lineas.append("Plan de accion (primeras prioridades):")
                for p in plan[:6]:
                    lineas.append("- %s (%s): %s Responsable: %s. Fecha limite: %s." % (
                        p.get("ref"), p.get("estado"), p.get("accion"), p.get("responsable"),
                        p.get("fecha_limite")))
        else:
            lineas.append("Aun no se ha hecho ninguna auditoria interna.")
    except Exception as e:  # noqa: BLE001
        lineas.append("Auditorias: no disponibles (%s)." % e)
    if vista:
        lineas.append("El usuario esta viendo la seccion '%s' de la web." % vista[:60])
    return "\n".join(lineas)


def _consulta(sql, parametros=()):
    from psycopg.rows import tuple_row      # la conexion del almacen usa dict_row
    with nucleo.ALMACEN.conexion().cursor(row_factory=tuple_row) as cur:
        cur.execute(sql, parametros)
        return cur.fetchall()


def _corto(texto, n=150):
    texto = re.sub(r"\s+", " ", texto or "").strip()
    return texto if len(texto) <= n else texto[:n - 1].rstrip() + "…"


def _resumir_hallazgo(req, clasificacion, descripcion):
    """'6.1.2 Evaluación de riesgos (No conformidad mayor): Sin evidencia; se espera …' desde el markdown."""
    d = descripcion or ""
    tipo = re.search(r"Clasificaci[oó]n propuesta:\*\*\s*([^\n]+)", d)
    criterio = re.search(r"Criterio:\*\*\s*ISO/IEC 27701:2025,\s*[^ ]+\s*-\s*([^\n]+?)\.?\n", d)
    estado = re.search(r'estado "([^"]+)"', d)
    espera = re.search(r"(?:Se espera|Evidencia esperada):\s*([^\n]+)", d)
    titulo = re.split(r"\.\s*Evidencia esperada:", criterio.group(1))[0].strip() if criterio else ""
    partes = ["%s %s" % (req, titulo),
              "(%s)" % (tipo.group(1).strip() if tipo else clasificacion)]
    detalle = []
    if estado:
        detalle.append(estado.group(1))
    if espera:
        detalle.append("se espera: " + _corto(espera.group(1), 70))
    return " ".join(p.strip() for p in partes) + (": " + "; ".join(detalle) if detalle else "")


def _hechos_integridad(p):
    integ = nucleo.app_e1._integridad_sin_registrar(p)
    res = integ["resultados"]
    if integ["integro"]:
        return ("Integridad del expediente (verificada ahora, A.3.14): ÍNTEGRO. %d de %d evidencias con "
                "hash SHA-256 coincidente; 0 alteradas; 0 faltantes; cadena de custodia sin roturas."
                % (len(res["OK"]), integ["total"]))
    return ("Integridad del expediente (verificada ahora, A.3.14): ALERTA. %d evidencias con hash "
            "coincidente de %d; alteradas: %s; faltantes: %s; problemas en la cadena de custodia: %d." % (
                len(res["OK"]), integ["total"], ", ".join(res["ALTERADA"]) or "ninguna",
                ", ".join(res["FALTANTE"]) or "ninguna", len(integ["problemas_cadena"])))


def _hechos_auditorias(mensaje):
    filas = _consulta(
        "select a.id, a.codigo, a.nombre, a.fecha_inicio, a.fecha_fin, a.estado, a.ejecucion_agente, "
        "e.datos->'resultado'->'cobertura'->>'porcentaje_cobertura', "
        "e.datos->'resultado'->'cobertura'->>'controles_aplicables', "
        "e.datos->'resultado'->'aprobacion'->>'auditor', "
        "(select count(*) from hallazgos h where h.auditoria_id = a.id) "
        "from auditorias a left join ejecuciones e on e.id = a.ejecucion_agente "
        "where a.proyecto = 'unsa' order by a.codigo")
    lineas = ["Auditorías internas registradas (cada código con su ejecución del agente):"]
    for _id, cod, nombre, ini, fin, estado, ejec, cob, aplic, auditor, nc in filas:
        lineas.append(
            "- %s = ejecución %s: %s (%s a %s), estado %s; cobertura %s %% de %s controles aplicables; "
            "%d no conformidades registradas en el formulario PIMS-FO-01 de esa auditoría; aprobada por %s."
            % (cod, ejec or "-", nombre, ini, fin or "-", estado, cob or "?", aplic or "?", nc,
               auditor or "el auditor (simulado)"))
    lineas.append("- Qué significa la cobertura: es el porcentaje de controles aplicables que tienen evidencia "
                  "documental vigente en el expediente (estado Cubierto). Un 100 % significa que cada "
                  "control aplicable tiene su documento aprobado y vigente; NO demuestra que los controles "
                  "funcionen. La eficacia se verifica con registros de operación (entrevistas y muestreo) en "
                  "la auditoría interna completa AUD-2027-001 (programa PIMS-PR-03). Por eso el acta "
                  "PIMS-AC-01 (acuerdo AC-01-01) declara el PIMS conveniente y adecuado, pero aún no eficaz.")
    # detalle de no conformidades si la pregunta nombra una auditoria con hallazgos
    pide_nc = re.search(r"no conformidad|hallazgo|FO-01|acci[oó]n(es)? correctiva", mensaje, re.I)
    for _id, cod, *_resto, nc in filas:
        if pide_nc and cod in mensaje and nc:
            detalle = _consulta(
                "select h.requisito, h.clasificacion, h.descripcion, ac.responsable, ac.fecha_compromiso "
                "from hallazgos h left join acciones ac on ac.hallazgo_id = h.id "
                "where h.auditoria_id = %s order by h.id", (_id,))
            clases = {}
            for _req, clas, *_ in detalle:
                clases[clas] = clases.get(clas, 0) + 1
            lineas.append("No conformidades de %s registradas en PIMS-FO-01 (%d en total: %s):" % (
                cod, len(detalle), ", ".join("%d %s" % (n, c) for c, n in clases.items())))
            for req, clas, desc, resp, fecha in detalle:
                lineas.append("  - %s; responsable: %s; plazo %s." % (
                    _resumir_hallazgo(req, clas, desc), resp or "-", fecha or "-"))
    return lineas


def _hechos_evidencias_por_control(mensaje):
    refs = sorted(set(re.findall(r"\b(A\.\d+(?:\.\d+){1,2}|(?:[4-9]|10)\.\d+(?:\.\d+)?)\b", mensaje)))
    lineas = []
    for ref in refs[:4]:
        filas = _consulta(
            "select e.codigo, e.titulo, e.tipo, e.fecha_documento from evidencias e "
            "join evidencia_requisito r on r.evidencia_id = e.id "
            "where e.proyecto = 'unsa' and r.requisito = %s and e.estado <> 'obsoleto' "
            "and not exists (select 1 from documentos_pims d where d.evidencia_id = e.id "
            "and d.estado = 'obsoleto') order by e.codigo", (ref,))
        if filas:
            lineas.append("Evidencias vigentes asociadas a %s (%d, lista completa):" % (ref, len(filas)))
            lineas.extend("  - %s %s (tipo %s; fecha del documento %s%s)" % (
                c, _corto(t, 110), tipo, f or "-",
                "" if re.search(r"\(v\d", t or "") else "; documento externo sin código de versión")
                for c, t, tipo, f in filas)
        elif re.match(r"^(A\.|\d)", ref):
            lineas.append("Evidencias vigentes asociadas a %s: ninguna registrada." % ref)
        obsoletas = _consulta(
            "select e.codigo, d.codigo, d.version from evidencias e "
            "join evidencia_requisito r on r.evidencia_id = e.id "
            "join documentos_pims d on d.evidencia_id = e.id "
            "where e.proyecto = 'unsa' and r.requisito = %s and d.estado = 'obsoleto' order by e.codigo", (ref,))
        if obsoletas:
            lineas.append("  No respaldan %s (versiones obsoletas, reemplazadas por la vigente): %s. No las "
                          "menciones ni uses sus datos (versión, fecha) para otras evidencias." % (
                              ref, ", ".join("%s = %s v%s" % o for o in obsoletas)))
    return lineas


def _hechos_documentos_propios():
    filas = _consulta(
        "select l.codigo, l.titulo, l.requisitos, d.version from lista_maestra_pims l "
        "left join documentos_pims d on d.codigo = l.codigo and d.proyecto = l.proyecto "
        "and d.estado = 'aprobado' where l.proyecto = 'unsa' and l.equipo = %s order by l.orden",
        (EQUIPO_PROPIO,))
    todos = []
    lineas = ["Documentos PIMS que elabora el %s (%d, lista completa, requisitos según la lista "
              "maestra PIMS-RG-01):" % (EQUIPO_PROPIO, len(filas))]
    for cod, titulo, reqs, version in filas:
        lineas.append("  - %s %s (v%s): %s" % (cod, titulo, version or "-", ", ".join(reqs or [])))
        todos.extend(r for r in reqs or [] if r not in todos)
    clave = lambda r: [(0, int(x)) if x.isdigit() else (1, x) for x in re.split(r"\.", r)]  # noqa: E731
    lineas.append("  Cláusulas y controles que cubren en conjunto: %s." % ", ".join(sorted(todos, key=clave)))
    return lineas


def _menciones_documentos(mensaje):
    """Extractos de los documentos PIMS vigentes que nombran un codigo de la pregunta."""
    codigos = sorted(set(re.findall(r"\bAUD-\d{4}-\d{3}\b", mensaje)))
    lineas = []
    for cod in codigos[:2]:
        filas = _consulta(
            "select d.codigo, p.texto from documentos_pims d join documento_paginas p "
            "on p.documento_id = d.documento_id where d.proyecto = 'unsa' and d.estado = 'aprobado' "
            "and p.texto like %s order by d.codigo", ("%" + cod + "%",))
        extractos = []
        for doc, texto in filas:
            # cada linea del texto guardado es un parrafo o una fila de tabla: se toma entera
            for linea in texto.splitlines():
                if cod not in linea:
                    continue
                linea = re.sub(r"\s+", " ", linea).strip()
                if len(linea) > 450:
                    i = linea.index(cod)
                    linea = "…" + linea[max(0, i - 200): i + 250] + "…"
                extractos.append("  - %s: «%s»" % (doc, linea))
        if extractos:
            lineas.append("Lo que dicen los documentos PIMS vigentes sobre %s:" % cod)
            lineas.extend(extractos[:4])
    return lineas


def _hechos_verificados(mensaje, p):
    """Bloque determinista, consultado en PostgreSQL, que manda sobre el RAG."""
    lineas = ["HECHOS VERIFICADOS (base de datos del agente, consultada ahora):"]
    partes = [lambda: [_hechos_integridad(p)], lambda: _hechos_auditorias(mensaje),
              lambda: _hechos_evidencias_por_control(mensaje)]
    if re.search(r"grupo 6|nuestro|elabora|propios|del agente|evidencia y auditor", mensaje, re.I):
        partes.append(_hechos_documentos_propios)
    partes.append(lambda: _menciones_documentos(mensaje))
    obligatorios = []
    for parte in partes:
        try:
            nuevas = parte()
        except Exception as e:  # noqa: BLE001  (sin BD el chat sigue con el RAG)
            nuevas = ["(dato no disponible: %s)" % e]
        lineas.extend(nuevas)
        # las listas completas (evidencias de un control, documentos propios) se nombran todas
        if parte in (_hechos_documentos_propios,) or any("Evidencias vigentes asociadas" in l for l in nuevas):
            for l in nuevas:
                m = re.match(r"\s+- (EV-\d{4}|PIMS-[A-Z]+-\d+)\b", l)
                if m and m.group(1) not in obligatorios:
                    obligatorios.append(m.group(1))
    if obligatorios:
        lineas.append("La respuesta debe nombrar TODOS estos elementos, sin omitir ninguno: %s."
                      % ", ".join(obligatorios))
    return "\n".join(lineas)


# ---------------------------------------------------------------- respuestas verificadas
# Las consultas de datos (integridad, evidencias de un control, documentos propios,
# resultado o no conformidades de una auditoria, auditoria planificada) se responden con
# la base de datos: el modelo de 7B cambiaba versiones, listas y codigos de una corrida a
# otra. La IA solo agrega un comentario sin cifras (principio de la skill del E1: el
# calculo lo hace el codigo, el modelo aporta juicio).

INSTRUCCION_COMENTARIO = (
    "Eres AUDITA-PIMS, asistente del auditor interno del PIMS de la UNSA. Recibes una respuesta "
    "ya verificada con la base de datos del agente. Escribe UNA sola frase (maximo 35 palabras) "
    "en espanol con el siguiente paso practico que recomiendas al auditor. No repitas la "
    "respuesta; no menciones numeros, porcentajes, fechas ni versiones (solo puedes citar "
    "codigos que figuren en la respuesta); no uses cuantificadores como todos, todas, mayoria o "
    "minoria; no agregues hechos.")

# Un comentario que cuantifica o cita codigos puede contradecir la respuesta verificada.
_COMENTARIO_PROHIBIDO = re.compile(
    r"\d|\b(EV|PIMS|AUD)-|\bA\.\d|\b(todos|todas|mayor[ií]a|minor[ií]a|ning[uú]n|ninguna|"
    r"completamente|totalmente|siempre)\b", re.I)


def _comentario(mensaje, verificada):
    """Comentario breve de la IA; se descarta si cuantifica o cita codigos (dos intentos)."""
    for intento in range(2):
        extra = "" if not intento else (" Tu intento anterior incluia cifras, codigos o "
                                         "cuantificadores: escribe la frase sin ellos.")
        texto = "".join(_generar([
            {"role": "system", "content": INSTRUCCION_COMENTARIO + extra},
            {"role": "user", "content": "PREGUNTA:\n%s\n\nRESPUESTA VERIFICADA:\n%s" % (mensaje, verificada)}],
            max_tokens=120)).strip()
        # los codigos que ya figuran en la respuesta verificada se pueden citar
        revisado = re.sub(r"\b(?:EV-\d{4}|PIMS-[A-Z]+-\d+|AUD-\d{4}-\d{3}|A\.\d+(?:\.\d+)*|\d+\.\d+(?:\.\d+)*)\b",
                          lambda m: "" if m.group(0) in verificada else m.group(0), texto)
        if texto and not _COMENTARIO_PROHIBIDO.search(revisado):
            return texto
    return ""


def _md_integridad(p):
    integ = nucleo.app_e1._integridad_sin_registrar(p)
    res = integ["resultados"]
    n, fecha, hash_ = _consulta("select n, to_char(fecha, 'DD-MM-YYYY HH24:MI'), hash_linea from cadena_custodia "
                                "where proyecto = 'unsa' order by n desc limit 1")[0]
    estado = "**Íntegro**" if integ["integro"] else "**Con alerta**"
    return ("Estado de integridad del expediente de la UNSA (control A.3.14), verificado ahora: %s.\n\n"
            "- Evidencias con hash SHA-256 coincidente: **%d de %d**.\n"
            "- Evidencias alteradas: %s. Evidencias faltantes: %s.\n"
            "- Cadena de custodia: %s; %d eslabones, el último (n.° %d, %s) sellado con `%s…`.\n\n"
            "Cada eslabón guarda el hash del anterior, así que cualquier cambio en una evidencia o en "
            "el registro rompe la cadena y aparece aquí." % (
                estado, len(res["OK"]), integ["total"], ", ".join(res["ALTERADA"]) or "ninguna",
                ", ".join(res["FALTANTE"]) or "ninguna",
                "sin roturas" if not integ["problemas_cadena"] else "%d problemas" % len(integ["problemas_cadena"]),
                n, n, fecha, (hash_ or "")[:12]))


def _auditoria(cod):
    filas = _consulta(
        "select a.id, a.codigo, a.fecha_inicio, a.estado, a.ejecucion_agente, "
        "e.datos->'resultado'->'cobertura'->>'porcentaje_cobertura', "
        "e.datos->'resultado'->'cobertura'->>'controles_aplicables', "
        "e.datos->'resultado'->'aprobacion'->>'auditor', "
        "(select count(*) from hallazgos h where h.auditoria_id = a.id) "
        "from auditorias a left join ejecuciones e on e.id = a.ejecucion_agente "
        "where a.proyecto = 'unsa' and a.codigo = %s", (cod,))
    return filas[0] if filas else None


SIGNIFICADO_COBERTURA = (
    "**Qué significa la cobertura.** Es el porcentaje de controles aplicables que tienen evidencia "
    "documental vigente en el expediente. Una cobertura completa indica que cada control aplicable "
    "tiene su documento aprobado y vigente, pero **no demuestra que los controles funcionen**: la "
    "eficacia se verifica con registros de operación (entrevistas y muestreo) en la auditoría "
    "interna completa AUD-2027-001 del programa PIMS-PR-03. Por eso el acta PIMS-AC-01 (acuerdo "
    "AC-01-01) declara el PIMS conveniente y adecuado, pero aún no eficaz.")


def _md_resultado_auditoria(a):
    _id, cod, fecha, estado, ejec, cob, aplic, auditor, nc = a
    return ("Resultado de **%s** (ejecución del agente `%s`, %s):\n\n"
            "- Estado: %s.\n- Cobertura: **%s %%** de %s controles aplicables.\n"
            "- No conformidades registradas en su PIMS-FO-01: **%d**.\n"
            "- Aprobada por: %s.\n\n%s" % (
                cod, ejec, fecha.strftime("%d-%m-%Y"), estado.lower(), cob, aplic, nc,
                auditor or "el auditor (simulado)", SIGNIFICADO_COBERTURA))


def _md_no_conformidades(a):
    _id, cod, fecha, *_ = a
    detalle = _consulta(
        "select h.requisito, h.clasificacion, h.descripcion, ac.responsable, ac.fecha_compromiso "
        "from hallazgos h left join acciones ac on ac.hallazgo_id = h.id "
        "where h.auditoria_id = %s order by ac.fecha_compromiso, h.id", (_id,))
    if not detalle:
        return "En el PIMS-FO-01 de **%s** no se registraron no conformidades." % cod
    tipos = {}
    for req, clas, desc, *_ in detalle:
        t = re.search(r"Clasificaci[oó]n propuesta:\*\*\s*([^\n]+)", desc or "")
        t = (t.group(1).strip() if t else clas).split(" u ")[0]
        tipos[t] = tipos.get(t, 0) + 1
    salida = ["En el formulario PIMS-FO-01 de **%s** (%s) se registraron **%d no conformidades** "
              "(%s):\n" % (cod, fecha.strftime("%d-%m-%Y"), len(detalle),
                           ", ".join("%d %s" % (n, t.lower()) for t, n in tipos.items()))]
    for i, (req, clas, desc, resp, plazo) in enumerate(detalle, 1):
        salida.append("%d. %s; plazo %s." % (i, _resumir_hallazgo(req, clas, desc).replace("se espera:", "se espera"),
                                              plazo.strftime("%d-%m-%Y") if plazo else "-"))
    return "\n".join(salida)


def _md_auditoria_planificada(cod):
    fila, acuerdos = None, []
    for doc, texto in _consulta(
            "select d.codigo, p.texto from documentos_pims d join documento_paginas p "
            "on p.documento_id = d.documento_id where d.proyecto = 'unsa' and d.estado = 'aprobado' "
            "and p.texto like %s order by d.codigo", ("%" + cod + "%",)):
        for linea in texto.splitlines():
            celdas = [c.strip() for c in linea.split("|")]
            if doc == "PIMS-PR-03" and celdas[0] == cod and len(celdas) >= 5:
                fila = celdas
            elif doc == "PIMS-AC-01" and cod in linea and len(celdas) >= 2:
                acuerdos.append("%s: %s" % (celdas[0], celdas[1]))
    if not fila:
        return None
    salida = ["**%s** según el programa de auditoría PIMS-PR-03:\n" % cod,
              "- Tipo: %s." % fila[1], "- Alcance y muestra: %s." % fila[2],
              "- Periodo: %s." % fila[3], "- Método: %s." % fila[4]]
    if len(fila) > 5:
        salida.append("- Estado: %s." % fila[5].lower())
    salida.append("\nLo que el auditor debe verificar:\n")
    salida.append("1. La **eficacia** de los controles del PIMS, no solo que existan sus documentos: "
                  "registros de operación de los procesos de la muestra, mediante entrevistas y muestreo.")
    salida.append("2. El cierre y la eficacia de las acciones correctivas de las auditorías anteriores "
                  "(PIMS-PR-02).")
    if acuerdos:
        salida.append("3. Lo que acordó la dirección en el acta PIMS-AC-01:")
        salida.extend("   - %s" % a for a in acuerdos)
    return "\n".join(salida)


def _md_evidencias_control(ref):
    filas = _consulta(
        "select e.codigo, e.titulo, e.fecha_documento from evidencias e "
        "join evidencia_requisito r on r.evidencia_id = e.id "
        "where e.proyecto = 'unsa' and r.requisito = %s and e.estado <> 'obsoleto' "
        "and not exists (select 1 from documentos_pims d where d.evidencia_id = e.id "
        "and d.estado = 'obsoleto') order by e.codigo", (ref,))
    obsoletas = _consulta(
        "select e.codigo, d.codigo, d.version from evidencias e "
        "join evidencia_requisito r on r.evidencia_id = e.id "
        "join documentos_pims d on d.evidencia_id = e.id "
        "where e.proyecto = 'unsa' and r.requisito = %s and d.estado = 'obsoleto' order by e.codigo", (ref,))
    nombre = _consulta("select nombre from requisitos where codigo = %s", (ref,))
    if not filas:
        return "El control %s no tiene evidencias vigentes en el expediente." % ref
    salida = ["El control **%s**%s está respaldado por **%d evidencias vigentes** del expediente:\n" % (
        ref, (" (%s)" % nombre[0][0]) if nombre else "", len(filas))]
    for cod, titulo, fecha in filas:
        salida.append("- **%s**: %s (documento del %s)." % (
            cod, titulo, fecha.strftime("%d-%m-%Y") if fecha else "-"))
    if obsoletas:
        salida.append("\nNo cuenta como respaldo: %s, versión obsoleta reemplazada por la vigente." % (
            ", ".join("%s (%s v%s)" % o for o in obsoletas)))
    return "\n".join(salida)


def _md_documentos_propios():
    filas = _consulta(
        "select l.codigo, l.titulo, l.requisitos, d.version from lista_maestra_pims l "
        "left join documentos_pims d on d.codigo = l.codigo and d.proyecto = l.proyecto "
        "and d.estado = 'aprobado' where l.proyecto = 'unsa' and l.equipo = %s order by l.orden",
        (EQUIPO_PROPIO,))
    todos = []
    salida = ["El Grupo 6 (Evidencia y Auditoría) elabora **%d documentos** de la lista maestra "
              "PIMS-RG-01:\n" % len(filas)]
    for i, (cod, titulo, reqs, version) in enumerate(filas, 1):
        salida.append("%d. **%s** %s (v%s): %s." % (i, cod, titulo, version or "-", ", ".join(reqs or [])))
        todos.extend(r for r in reqs or [] if r not in todos)
    clave = lambda r: [(0, int(x)) if x.isdigit() else (1, x) for x in r.split(".")]  # noqa: E731
    clausulas = [r for r in sorted(todos, key=clave) if not r.startswith("A.")]
    controles = [r for r in sorted(todos, key=clave) if r.startswith("A.")]
    salida.append("\nEn conjunto cubren las cláusulas **%s** y los controles del Anexo A **%s** de "
                  "ISO/IEC 27701:2025." % (", ".join(clausulas), ", ".join(controles)))
    return "\n".join(salida)


def respuesta_verificada(mensaje, p):
    """Respuesta en markdown armada con la BD, o None si la pregunta no es una consulta de datos."""
    if nucleo.ALMACEN is None:
        return None
    m = mensaje or ""
    codigos = re.findall(r"\bAUD-\d{4}-\d{3}\b", m)
    if codigos:
        a = _auditoria(codigos[0])
        if a and re.search(r"no conformidad|hallazgo|FO-01|acci[oó]n(es)? correctiva", m, re.I):
            return _md_no_conformidades(a)
        if a and re.search(r"resultado|cobertura|c[oó]mo (fue|sali[oó])", m, re.I):
            return _md_resultado_auditoria(a)
        if not a and re.search(r"verificar|revisar|pr[oó]xima|planific|alcance|qu[ée] (har[aá]|incluye)", m, re.I):
            return _md_auditoria_planificada(codigos[0])
        return None
    ref = re.search(r"\b(A\.\d+(?:\.\d+){1,2}|(?:[4-9]|10)\.\d+(?:\.\d+)?)\b", m)
    if ref and re.search(r"evidencia|respald|sustent|documento", m, re.I):
        return _md_evidencias_control(ref.group(1))
    if re.search(r"documentos", m, re.I) and re.search(r"grupo 6|elabora|nuestro", m, re.I):
        return _md_documentos_propios()
    if re.search(r"integridad", m, re.I) and re.search(r"expediente|evidencias", m, re.I):
        return _md_integridad(p)
    return None


def _generar(mensajes, max_tokens=MAX_TOKENS_RESPUESTA):
    """Respuesta de Ollama en trozos (stream=True)."""
    cuerpo = {"model": llm_local.MODELO_CHAT, "messages": mensajes, "stream": True,
              "options": {"temperature": 0.1, "num_ctx": 12288, "num_predict": max_tokens}}
    peticion = urllib.request.Request(llm_local.OLLAMA_URL + "/api/chat",
                                      data=json.dumps(cuerpo).encode("utf-8"),
                                      headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(peticion, timeout=600) as r:
            for linea in r:
                if not linea.strip():
                    continue
                d = json.loads(linea.decode("utf-8"))
                if d.get("error"):
                    raise llm_local.ErrorModelo(d["error"])
                trozo = (d.get("message") or {}).get("content", "")
                if trozo:
                    yield trozo
                if d.get("done"):
                    return
    except urllib.error.HTTPError as e:
        raise llm_local.ErrorModelo("Ollama devolvio %s: %s" % (e.code, e.read().decode("utf-8", "replace")))
    except urllib.error.URLError as e:
        raise llm_local.ErrorModelo("No se pudo conectar con Ollama en %s (%s). Inicia Ollama y vuelve "
                                    "a intentarlo." % (llm_local.OLLAMA_URL, e.reason))


def conversar(mensaje, historial=None, vista=""):
    """Generador de eventos {'tipo': estado|fuentes|texto|fin|error, ...} para la web."""
    mensaje = (mensaje or "").strip()[:MAX_PREGUNTA]
    if not mensaje:
        yield {"tipo": "error", "texto": "Escribe una pregunta."}
        return
    if pide_datos_personales(mensaje):
        # Guardarrail determinista: ni siquiera se consulta el expediente ni el modelo.
        yield {"tipo": "estado", "texto": "Solicitud de datos personales: se rechaza", "modelo": "regla de privacidad"}
        yield {"tipo": "fuentes", "fuentes": FUENTES_DATOS_PERSONALES}
        yield {"tipo": "texto", "texto": RESPUESTA_DATOS_PERSONALES}
        yield {"tipo": "fin"}
        return
    try:
        if nucleo.PREPARACION.get("estado") == "sin_ia":
            raise llm_local.ErrorModelo("La IA local no está disponible: " + nucleo.PREPARACION.get("detalle", ""))
        yield {"tipo": "estado", "texto": "Buscando en el expediente y los documentos PIMS",
               "modelo": llm_local.MODELO_CHAT}
        if nucleo.PREPARACION.get("estado") == "preparando":
            yield {"tipo": "estado", "texto": "Los índices de búsqueda aún se están preparando; esta vez tardará más"}
        herramientas._asegurar_preparado()
        p = nucleo.proyecto("unsa")
        _, resumen = herramientas._resumen(p)
        rag = p.preparar_rag()
        fragmentos = rag.buscar(mensaje, k=5)
        yield {"tipo": "estado", "texto": "Consultando el texto de ISO/IEC 27701:2025"}
        fragmentos += asistente._fragmentos_norma(rag, mensaje, {f["texto"] for f in fragmentos})
        for ev_id in sorted(set(re.findall(r"EV-\d{4}", mensaje))):
            ya = {f["texto"] for f in fragmentos}
            fragmentos.extend(dict(f, similitud=None) for f in rag.fragmentos
                              if f["ref"] == ev_id and f["texto"] not in ya)
        verificada = respuesta_verificada(mensaje, p)
        fuentes, vistas = [], set()
        if verificada:
            fuentes.append({"fuente": "Base de datos pims_auditoria (PostgreSQL)", "tipo": "registro",
                            "ref": "BD", "similitud": None})
            for cod in dict.fromkeys(re.findall(r"\b(EV-\d{4}|PIMS-[A-Z]+-\d+)\b", verificada)):
                fuentes.append({"fuente": cod, "tipo": "evidencia" if cod.startswith("EV") else "documento",
                                "ref": cod, "similitud": None})
                vistas.add((cod, cod))
        for f in fragmentos:
            clave = (f["fuente"], f.get("ref"))
            if clave not in vistas and not (verificada and f["tipo"] != "norma"):
                vistas.add(clave)
                fuentes.append({"fuente": f["fuente"], "tipo": f["tipo"], "ref": f.get("ref"),
                                "similitud": f.get("similitud")})
        yield {"tipo": "fuentes", "fuentes": fuentes}

        if verificada:
            yield {"tipo": "estado", "texto": "Respuesta verificada con la base de datos; la IA agrega un comentario"}
            yield {"tipo": "texto", "texto": verificada}
            yield {"tipo": "estado", "texto": "La IA redacta una recomendación"}
            comentario = _comentario(mensaje, verificada)
            if comentario:
                yield {"tipo": "texto", "texto": "\n\n**Recomendación de la IA:** " + comentario}
            yield {"tipo": "fin"}
            return

        mensajes = [{"role": "system", "content": asistente._instrucciones() + INSTRUCCION_PROYECTO}]
        for turno in (historial or [])[-MAX_HISTORIAL:]:
            if turno.get("role") in ("user", "assistant") and isinstance(turno.get("content"), str):
                mensajes.append({"role": turno["role"], "content": turno["content"][:4000]})
        aviso = ""
        if "ALERTA DE INTEGRIDAD" in (resumen or ""):
            aviso = ("\n\nIMPORTANTE: hay una ALERTA DE INTEGRIDAD en el estado del expediente. Si la "
                     "pregunta trata del expediente, la auditoria o el cumplimiento, empieza con esa alerta.")
        hechos = _hechos_verificados(mensaje, p) if nucleo.ALMACEN is not None else ""
        mensajes.append({"role": "user", "content": asistente._bloque_contexto(fragmentos, resumen)
                         + "\n\n" + _contexto_proyecto(vista) + aviso
                         + ("\n\n" + hechos if hechos else "")
                         + "\n\nPREGUNTA DEL USUARIO:\n" + mensaje})
        yield {"tipo": "estado", "texto": "Redactando la respuesta"}
        for trozo in _generar(mensajes):
            yield {"tipo": "texto", "texto": trozo}
        yield {"tipo": "fin"}
    except (llm_local.ErrorModelo, nucleo.ErrorAgente) as e:
        yield {"tipo": "error", "texto": str(e)}
    except Exception as e:  # noqa: BLE001  (cualquier fallo se informa en el chat, no rompe la web)
        yield {"tipo": "error", "texto": "No se pudo responder: %s" % e}
