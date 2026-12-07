"""Prepara las figuras del informe a partir de las capturas del agente.

Las capturas del panel de chat son angostas y muy altas: si pasan de ALTO_MAX se
parten en dos columnas cortando por una franja sin texto, para que entren en A4.

    python preparar_figuras.py <carpeta_capturas>
"""
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent
ORIGEN = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI / "capturas"
DESTINO = AQUI / "figuras"
ALTO_MAX = 1500


def fila_vacia(img, cerca):
    """Fila más cercana a 'cerca' cuyo contenido es casi uniforme (sin texto)."""
    gris = img.convert("L")
    ancho, alto = gris.size
    for d in range(0, alto // 3):
        for y in (cerca - d, cerca + d):
            if 0 < y < alto:
                fila = gris.crop((20, y, ancho - 20, y + 1)).getextrema()
                if fila[1] - fila[0] < 6:
                    return y
    return cerca


def quitar_hueco(img, deja=30):
    """Quita la franja vacía más larga (entre la respuesta y la caja de texto)."""
    gris = img.convert("L")
    ancho, alto = gris.size
    vacia = [gris.crop((20, y, ancho - 20, y + 1)).getextrema() for y in range(alto)]
    vacia = [hi - lo < 6 for lo, hi in vacia]
    mejor, inicio, run = (0, 0), None, 0
    for y, v in enumerate(vacia + [False]):
        if v:
            inicio = y if inicio is None else inicio
        elif inicio is not None:
            if y - inicio > mejor[1] - mejor[0]:
                mejor = (inicio, y)
            inicio = None
    a, b = mejor
    if b - a <= deja * 3:
        return img
    nueva = Image.new("RGB", (ancho, alto - (b - a) + deja), "white")
    nueva.paste(img.crop((0, 0, ancho, a + deja // 2)), (0, 0))
    nueva.paste(img.crop((0, b - deja // 2, ancho, alto)), (0, a + deja // 2))
    return nueva


def trozos(img):
    """Parte la captura en tramos de hasta ALTO_MAX cortando por filas sin texto."""
    salida, y0 = [], 0
    n = -(-img.height // ALTO_MAX)
    paso = img.height / n
    for i in range(1, n):
        corte = fila_vacia(img, int(i * paso))
        salida.append(img.crop((0, y0, img.width, corte)))
        y0 = corte
    salida.append(img.crop((0, y0, img.width, img.height)))
    return salida


def dos_columnas(a, b=None):
    ancho = a.width
    b = b or Image.new("RGB", (ancho, 10), "white")
    sep = 40
    lienzo = Image.new("RGB", (ancho * 2 + sep, max(a.height, b.height)), "white")
    lienzo.paste(a, (0, 0))
    lienzo.paste(b, (ancho + sep, 0))
    d = ImageDraw.Draw(lienzo)
    d.line([(ancho + sep // 2, 0), (ancho + sep // 2, lienzo.height)], fill=(150, 150, 150), width=2)
    d.rectangle([0, 0, lienzo.width - 1, lienzo.height - 1], outline=(150, 150, 150), width=2)
    return lienzo


DESTINO.mkdir(exist_ok=True)
for png in sorted(ORIGEN.glob("*.png")):
    img = Image.open(png).convert("RGB")
    if png.stem.endswith("_chat"):
        img = quitar_hueco(img)
    if png.stem.endswith("_chat") and img.height > ALTO_MAX:
        # cada figura lleva dos tramos; una respuesta muy larga ocupa varias figuras
        partes = trozos(img)
        for k in range(0, len(partes), 2):
            fig = dos_columnas(*partes[k:k + 2])
            nombre = png.name if k == 0 else "%s_%d.png" % (png.stem, k // 2 + 1)
            fig.save(DESTINO / nombre, optimize=True)
            print(nombre, fig.size)
        continue
    elif png.stem.endswith("_chat"):
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, img.width - 1, img.height - 1], outline=(150, 150, 150), width=2)
    img.save(DESTINO / png.name, optimize=True)
    print(png.name, img.size)
if (ORIGEN / "respuestas.json").exists():
    shutil.copy(ORIGEN / "respuestas.json", DESTINO / "respuestas.json")
