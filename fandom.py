"""Carrusel diario de remeras con estampas fandom originales (sin personajes, bandas ni marcas reales).
Cada estampa la dibuja FLUX en Cloudflare sobre negro o blanco, lleva el título con letra de verdad y se imprime sobre fotos de remeras lisas (fandom/maquetas).

    python fandom.py [--tema gatos] [--publicar]
"""
import argparse
import sys

import cine

NEGRA = "black heavyweight cotton oversized t-shirt, completely plain and blank, no print, no logo, no label text"
MAQUETAS = {
    "percha": f"Product photo of a {NEGRA}, hanging on a wooden hanger on a clothing rail against a raw concrete wall, front view, centered, soft side light, realistic, streetwear brand catalog.",
    "piso": f"Top view flat lay product photo of a {NEGRA}, neatly laid flat on a dark grey concrete floor, front side, whole t-shirt visible, natural soft wrinkles, realistic.",
    "chica": f"Street style photo of a young woman cropped from the lips down, wearing a {NEGRA} and baggy jeans, standing facing the camera in front of a graffiti free brick wall, arms relaxed at her sides, daylight, realistic.",
    "chico": f"Street style photo of a young man cropped from the lips down, wearing a {NEGRA} and cargo pants, standing facing the camera, night city street with neon bokeh, hands in pockets, realistic.",
    "blanca": "Product photo of a white heavyweight cotton oversized t-shirt, completely plain and blank, no print, no logo, hanging on a black hanger against a dark green wall, front view, centered, soft light, realistic, streetwear brand catalog.",
    "chica-blanca": "Street style photo of a young woman cropped from the lips down, wearing a white oversized t-shirt completely plain and blank, no print, no logo, and black skirt, standing facing the camera against a red wall, arms relaxed, realistic.",
}


def maquetas():
    for nombre, texto in MAQUETAS.items():
        for i in range(2):
            destino = cine.RAIZ / f"fandom/maquetas/{nombre}-{i}.jpg"
            if not destino.exists():
                destino.parent.mkdir(parents=True, exist_ok=True)
                cine.pedir_imagen(texto, [], 11 + i).save(destino, quality=94)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--maquetas", action="store_true")
    if ap.parse_args().maquetas:
        sys.exit(maquetas())
