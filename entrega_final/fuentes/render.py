"""Renderiza un HTML a JPG (página completa) con Chrome headless."""
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

html, jpg, ancho = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3])
png = jpg.with_suffix(".png")
with sync_playwright() as p:
    nav = p.chromium.launch(channel="chrome", headless=True)
    pag = nav.new_page(viewport={"width": ancho, "height": 800}, device_scale_factor=2)
    pag.goto(html.resolve().as_uri())
    pag.wait_for_timeout(600)
    pag.screenshot(path=str(png), full_page=True)
    nav.close()
Image.open(png).convert("RGB").save(jpg, "JPEG", quality=93, optimize=True)
png.unlink()
print(jpg, Image.open(jpg).size)
