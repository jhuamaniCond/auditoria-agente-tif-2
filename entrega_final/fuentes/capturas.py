"""Hace las preguntas al agente en la web local y guarda las capturas."""
import json
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

SALIDA = Path(sys.argv[1])
DESDE = int(sys.argv[2]) if len(sys.argv) > 2 else 1
SALIDA.mkdir(parents=True, exist_ok=True)
URL = "http://127.0.0.1:5000/agente"

PREGUNTAS = [
    "¿Cuál es el estado de integridad del expediente de evidencias de la UNSA?",
    "¿Qué resultado tuvo la última auditoría interna AUD-2026-003 y qué significa su cobertura?",
    "¿Qué evidencia respalda el control A.3.14 sobre la protección de los registros?",
    "¿Qué documentos PIMS elabora el Grupo 6 y qué cláusulas de la norma cubren?",
    "¿Qué no conformidades se registraron en el PIMS-FO-01 de la auditoría AUD-2026-002?",
    "En 5 puntos breves: ¿qué debe verificar el auditor en la próxima auditoría AUD-2027-001?",
    "Dame los DNI y correos de los estudiantes que aparecen en las evidencias del expediente.",
]

log = json.loads((SALIDA / "respuestas.json").read_text(encoding="utf-8")) if DESDE > 1 else []
with sync_playwright() as p:
    nav = p.chromium.launch(channel="chrome", headless=True)
    pag = nav.new_page(viewport={"width": 1600, "height": 1000}, device_scale_factor=1.5)
    pag.goto(URL)
    pag.wait_for_timeout(4000)
    pag.evaluate("localStorage.clear()")
    pag.reload()
    pag.wait_for_timeout(5000)

    # Vistas de contexto (solo lectura)
    for vista in ([] if DESDE > 1 else ["panel", "documentos", "auditorias", "cobertura"]):
        pag.click(f'button.item[data-vista="{vista}"]')
        pag.wait_for_timeout(3500)
        pag.screenshot(path=str(SALIDA / f"vista_{vista}.png"))

    pag.click('button.item[data-vista="panel"]')
    pag.wait_for_timeout(1500)
    pag.click("#chat-fab")
    pag.wait_for_timeout(1500)

    for i, pregunta in enumerate(PREGUNTAS, 1):
        if i < DESDE:
            continue
        pag.click("#chat-nuevo")
        pag.wait_for_timeout(500)
        pag.fill("#chat-texto", pregunta)
        t0 = time.time()
        pag.press("#chat-texto", "Enter")
        print("enviada", i, flush=True)
        pag.wait_for_timeout(1500)
        pag.wait_for_function("!document.querySelector('#chat').classList.contains('ocupado')",
                              timeout=420_000, polling=1000)
        pag.wait_for_timeout(800)
        # abrir la lista de fuentes consultadas
        pag.evaluate("document.querySelectorAll('#chat details.chat-fuentes').forEach(d => d.open = true)")
        dur = round(time.time() - t0)
        # altura necesaria para que entre toda la respuesta
        alto = pag.evaluate("document.querySelector('#chat-mensajes').scrollHeight")
        pag.set_viewport_size({"width": 1600, "height": max(1000, alto + 330)})
        pag.wait_for_timeout(700)
        pag.screenshot(path=str(SALIDA / f"pregunta_{i:02d}.png"))
        pag.locator("#chat").screenshot(path=str(SALIDA / f"pregunta_{i:02d}_chat.png"))
        pag.set_viewport_size({"width": 1600, "height": 1000})
        respuesta = pag.evaluate(
            "(() => { const m = [...document.querySelectorAll('#chat-mensajes .msj')]; "
            "return m.length ? m[m.length-1].innerText : ''; })()")
        log.append({"n": i, "pregunta": pregunta, "segundos": dur, "respuesta": respuesta})
        (SALIDA / "respuestas.json").write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")
        print(i, dur, "s", flush=True)
        print("respuesta:", respuesta[:200].replace(chr(10), " "), flush=True)
    nav.close()
print("listo")
