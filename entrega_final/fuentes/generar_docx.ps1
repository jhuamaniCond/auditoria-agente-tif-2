<#
.SYNOPSIS
  Regenera los entregables 2, 3 y 4 de la entrega final (Grupo 6).

.DESCRIPTION
  - Diagramas: diagramas/*.html -> ..\2_Arquitectura_tecnica_MAS_Grupo6.jpg y ..\3_Estructura_del_proyecto_Grupo6.jpg
  - Informe:   capturas/ -> figuras/ -> ..\4_Preguntas_y_respuestas_del_agente_Grupo6.docx
  Con -NuevasCapturas vuelve a preguntar al agente (necesita la web en http://127.0.0.1:5000/agente
  con AGENTE_LOGIN=0, PostgreSQL y Ollama). Las respuestas del modelo cambian en cada corrida:
  si se renuevan las capturas, hay que revisar las valoraciones de generar_informe.py.
  Requisitos: pip install playwright python-docx pillow openpyxl (usa Google Chrome instalado).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\generar_docx.ps1
  powershell -ExecutionPolicy Bypass -File .\generar_docx.ps1 -NuevasCapturas
#>
param([switch]$NuevasCapturas)
$ErrorActionPreference = "Stop"
$env:PYTHONIOENCODING = "utf-8"
Set-Location $PSScriptRoot
$Entrega = Split-Path $PSScriptRoot -Parent

if ($NuevasCapturas) { python capturas.py capturas }
python render.py diagramas\arquitectura.html "$Entrega\2_Arquitectura_tecnica_MAS_Grupo6.jpg" 2000
python render.py diagramas\estructura.html "$Entrega\3_Estructura_del_proyecto_Grupo6.jpg" 1700
python preparar_figuras.py capturas
python generar_informe.py
