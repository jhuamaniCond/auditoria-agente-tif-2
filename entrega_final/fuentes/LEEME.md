# Fuentes de la entrega final (Grupo 6)

| Entregable | Se genera con |
|---|---|
| `1_…zip` | Copia de `Entregable-3/documentos-pims/generados` y `pdf` (9 documentos del G6), `documentos-pims/registros`, `datos/salidas` (informes e incidentes), las exportaciones GESTITEL de la web (`/api/agente/gestitel/exportar` y `/documentos`) y `exportar_registros.py` (tablas de PostgreSQL a .xlsx) |
| `2_…jpg`, `3_…jpg` | `diagramas/arquitectura.html` y `diagramas/estructura.html` renderizados con `render.py` |
| `4_…docx` | `capturas.py` (pregunta al chat del agente y captura) → `preparar_figuras.py` → `generar_informe.py` |

Todo junto: `powershell -ExecutionPolicy Bypass -File generar_docx.ps1` (con `-NuevasCapturas` vuelve a preguntar al agente).

Las capturas son del 07-12-2026, modelo `qwen2.5:7b` local; el Excel de la BD y las exportaciones GESTITEL del zip son del mismo día. Las valoraciones del ítem 4 se
contrastaron con la base `pims_auditoria`: si se renuevan las capturas, hay que revisarlas.
