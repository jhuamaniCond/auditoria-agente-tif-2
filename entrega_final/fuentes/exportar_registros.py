"""Exporta los registros del Agente de Evidencia y Auditoría (PostgreSQL) a un .xlsx."""
import csv
import io
import subprocess
import sys

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

SALIDA = sys.argv[1]

HOJAS = [
    ("Auditorias", "Registro de auditorías internas (cl. 9.2)",
     "select codigo, tipo, nombre, alcance, objetivo, fecha_inicio, fecha_fin, lider, "
     "array_to_string(equipo_auditor, '; ') equipo_auditor, estado, ejecucion_agente "
     "from auditorias where proyecto='unsa' order by codigo"),
    ("Registro_evidencias", "Registro de evidencias del expediente con huella SHA-256 (A.3.14)",
     "select e.codigo, e.tipo, e.titulo, e.sha256, e.tamano_bytes, e.fecha_documento, "
     "to_char(e.fecha_registro,'YYYY-MM-DD HH24:MI') fecha_registro, e.responsable, e.fuente, e.version, e.estado, "
     "(select string_agg(requisito, ', ' order by orden) from evidencia_requisito r where r.evidencia_id=e.id) requisitos "
     "from evidencias e where proyecto='unsa' order by e.codigo"),
    ("Cadena_custodia", "Cadena de custodia encadenada (cada eslabón sella el anterior con SHA-256)",
     "select c.n, to_char(c.fecha,'YYYY-MM-DD HH24:MI:SS') fecha, c.accion, c.responsable, e.codigo evidencia, "
     "c.hash_anterior, c.hash_linea from cadena_custodia c left join evidencias e on e.id=c.evidencia_id "
     "where c.proyecto='unsa' order by c.n"),
    ("Hallazgos", "Hallazgos / no conformidades por auditoría (cl. 10.2)",
     "select a.codigo auditoria, h.requisito, h.clasificacion, h.descripcion, h.evidencia_texto, h.origen, "
     "h.correccion, h.analisis_causa, h.fecha_cierre from hallazgos h join auditorias a on a.id=h.auditoria_id "
     "order by a.codigo, h.id"),
    ("Plan_accion", "Plan de acción correctiva (PIMS-PR-02 / PIMS-FO-01)",
     "select a.codigo auditoria, h.requisito, ac.descripcion, ac.responsable, ac.fecha_compromiso, ac.estado, ac.avance "
     "from acciones ac join hallazgos h on h.id=ac.hallazgo_id join auditorias a on a.id=h.auditoria_id "
     "order by a.codigo, ac.id"),
    ("Lista_maestra_RG-01", "Lista maestra de información documentada PIMS-RG-01 (cl. 7.5)",
     "select orden, codigo, titulo, tipo, array_to_string(requisitos, ', ') requisitos, "
     "array_to_string(expedientes, ', ') expedientes, marca, equipo, propietario, confidencialidad "
     "from lista_maestra_pims where proyecto='unsa' order by orden"),
    ("Control_documental", "Control documental de los documentos PIMS según PIMS-PR-01",
     "select codigo, titulo, version, fecha_version, creado_por, aprobado_por, confidencialidad, propietario, "
     "valido_hasta, agente_autor, estado, coalesce(control->>'conforme', '') conforme "
     "from documentos_pims where proyecto='unsa' order by codigo, version"),
    ("Decisiones_humanas", "Decisiones del auditor / DPO en las puertas HITL",
     "select to_char(fecha,'YYYY-MM-DD HH24:MI') fecha, ejecucion, flujo, nodo, actor, origen, decision "
     "from decisiones_humanas where proyecto='unsa' order by fecha"),
]


def consultar(sql):
    salida = subprocess.run(
        ["docker", "exec", "pims_g6_postgres", "psql", "-U", "agente", "-d", "pims_auditoria",
         "-c", f"\\copy ({sql}) to stdout with csv header"],
        capture_output=True, check=True)
    return list(csv.reader(io.StringIO(salida.stdout.decode("utf-8"))))


wb = Workbook()
wb.remove(wb.active)
cab = PatternFill("solid", fgColor="8B1E3F")
for nombre, titulo, sql in HOJAS:
    filas = consultar(sql)
    ws = wb.create_sheet(nombre)
    ws["A1"] = f"{titulo} · UNSA · Agente de Evidencia y Auditoría (Grupo 6) · datos sintéticos"
    ws["A1"].font = Font(bold=True, size=12, color="8B1E3F")
    for j, valor in enumerate(filas[0], 1):
        c = ws.cell(row=3, column=j, value=valor)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = cab
    for i, fila in enumerate(filas[1:], 4):
        for j, valor in enumerate(fila, 1):
            ws.cell(row=i, column=j, value=valor).alignment = Alignment(vertical="top", wrap_text=len(valor) > 60)
    for j, col in enumerate(filas[0], 1):
        largo = max([len(col)] + [min(len(f[j - 1]), 60) for f in filas[1:]])
        ws.column_dimensions[get_column_letter(j)].width = min(max(10, largo + 2), 62)
    ws.freeze_panes = "A4"
    print(nombre, len(filas) - 1)
wb.save(SALIDA)
