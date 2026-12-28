"""Cortos con look de película: imágenes de FLUX.2 klein (Cloudflare) animadas con LTX 2.5 (Hugging Face). Cada imagen y cada video se piden una sola vez y quedan en cine/."""
import argparse
import base64
import io
import os
import shutil
import sys
from pathlib import Path

import requests
from PIL import Image

RAIZ = Path(__file__).parent
FLUX = "@cf/black-forest-labs/flux-2-klein-4b"
PELI = "Still frame from a stylized 3D animated feature film, painterly brushstroke textures, graphic shapes, expressive faces, rich color, golden hour light with long shadows, cinematic lens, depth of field, vertical composition. No text, no captions, no logos. "
ANIME = "Still frame from a 1990s hand-painted cel anime film, bold ink lines, hard two-tone cel shading, painted gouache background, film grain, slightly faded colors, dramatic low key lighting, vertical composition. No text, no captions, no logos. "

NICO = "Nico, a lanky 20 year old Argentine guy with messy dark curly hair, light brown skin, thick eyebrows, open sky blue shirt over a white t-shirt, black jeans, red canvas sneakers"
PERRO = "a scruffy medium sized caramel colored street dog with one floppy ear and a mischievous grin"
ABUELA = "a tiny cheerful Argentine grandmother with a white hair bun, big round red glasses, floral apron"
LULI = "Luli, a fierce 22 year old Argentine woman with short black bob hair, sharp eyes, silver hoop earrings, olive green bomber jacket"
CACHO = "Don Cacho, a tough 70 year old Argentine man with a big grey moustache, flat cap, deep wrinkles, burgundy knitted vest over a white shirt"

# nombre: (imágenes de referencia, imagen, movimiento)
CORTOS = {
    "abuela": (PELI, {
        "nico": ([], f"Full body character design of {NICO}, standing, plain light background.", None),
        "perro": ([], f"Full body character design of {PERRO}, standing, plain light background.", None),
        "1-olvido": (["nico"], f"{NICO}, the same man as image 0, jolts upright in his messy bed, hands on his head, eyes wide in comic panic, morning sun through the window blinds, a wall calendar behind him with one day circled in red.", None),
        "2-corre": (["nico"], f"{NICO}, the same man as image 0, sprinting towards the camera down a steep cobblestone street of colorful old houses in Cordoba Argentina, clutching a white paper shopping bag to his chest, jacaranda petals in the air, low angle wide lens, dynamic pose.",
                    "He sprints towards the camera down the street, shirt flapping, petals flying past, handheld tracking shot moving backwards in front of him."),
        "3-perro": (["nico", "perro"], f"{PERRO}, the same dog as image 1, leaps through the air biting the handle of a white paper shopping bag and snatching it away from the hands of {NICO}, the same man as image 0, who screams in comic shock, street corner, dynamic diagonal composition.",
                    "The dog snatches the bag and runs off to the left, the man stumbles, shouts and starts chasing it, fast whip pan following the dog."),
        "4-feria": (["nico", "perro"], f"Chase through a crowded street vegetable market: {PERRO}, the same dog as image 1, runs in the foreground with a white paper bag in its mouth, behind it {NICO}, the same man as image 0, crashes through a stall, oranges and lettuce flying everywhere, surprised vendors, low angle.",
                    "The dog gallops towards the camera with the bag, the man jumps over the crates behind it, oranges bounce and roll everywhere, fast tracking shot."),
        "5-salto": (["nico", "perro"], f"{NICO}, the same man as image 0, flying dive in slow motion over a neighborhood football match in a dusty plaza, arms stretched towards {PERRO}, the same dog as image 1, that holds a white paper bag, kids looking up with open mouths, dust and sun flare.", None),
        "6-abuela": (["nico", "perro", "@remera"], f"Sunset backyard birthday party with string lights and a grapevine: {ABUELA} laughs proudly wearing a white t-shirt with exactly the colorful printed badge of image 2 on the chest, next to her {NICO}, the same man as image 0, dirty and exhausted but smiling, and {PERRO}, the same dog as image 1, sits in front. Medium shot, the printed t-shirt clearly visible.",
                     "The grandmother laughs and dances with her arms up, the man laughs relieved, the dog wags its tail, string lights sway, slow push in."),
    }),
    "truco": (ANIME, {
        "luli": ([], f"Character design of {LULI}, waist up, plain background.", None),
        "cacho": ([], f"Character design of {CACHO}, waist up, plain background.", None),
        "1-club": ([], "Night, exterior of an old Argentine neighborhood social club with a warm lit doorway, wet cobblestone street, plane trees, a parked old bicycle, moths around a street lamp, moody and epic.", None),
        "2-mesa": (["luli", "cacho"], f"{LULI}, the same woman as image 0, and {CACHO}, the same man as image 1, face each other across a small wooden table holding playing cards close to their chests, a single hanging lamp above, a crowd of neighbors in the shadows, extreme tension, wide low angle.",
                   "Slow dolly in, the hanging lamp swings, dust floats in the light, both players stare at each other without blinking, the crowd holds its breath."),
        "3-ojos": (["cacho"], f"Extreme close up of the eyes of {CACHO}, the same man as image 0, one drop of sweat running down his temple, harsh lamp light.", None),
        "4-ojos": (["luli"], f"Extreme close up of the eyes of {LULI}, the same woman as image 0, confident half smile, harsh lamp light.", None),
        "5-grito": (["luli"], f"{LULI}, the same woman as image 0, stands up slamming one hand on the table and shouting with her mouth wide open, hair blown by the energy, radial speed lines, dramatic red and yellow background.",
                    "She slams the table and shouts at the camera, her hair and jacket blow in the wind, speed lines rush behind her, the camera shakes."),
        "6-carta": ([], "Extreme close up of a hand slamming a single playing card face down on a wooden table, circular shockwave of dust and light, glasses and beans jumping in the air, dramatic low angle.", None),
        "7-publico": ([], "A crowd of Argentine neighbors of all ages in an old social club, all with their mouths open and hands on their heads in exaggerated shock, warm lamp light, comic expressions.", None),
        "8-cacho": (["cacho"], f"{CACHO}, the same man as image 0, drops his cards and cries comic rivers of tears with a proud smile, spotlight from above.", None),
        "9-equipo": (["luli", "@remera"], f"Heroic team pose: {LULI}, the same woman as image 0 but without the jacket, in the center with arms crossed, and three friends of different ages beside her, all wearing identical white t-shirts with exactly the colorful printed badge of image 1 on the chest, wind, sunrise behind them, low angle, the printed t-shirts clearly visible.",
                     "The team stands proud while the wind moves their hair and t-shirts, golden sun rays, slow camera push in from below."),
    }),
}


def pedir_imagen(texto, refs, semilla):
    archivos = {"prompt": (None, texto), "width": (None, "768"), "height": (None, "1344"), "seed": (None, str(semilla))}
    for i, im in enumerate(refs):
        im = im.convert("RGB")
        im.thumbnail((511, 511))
        b = io.BytesIO()
        im.save(b, "PNG")
        archivos[f"input_image_{i}"] = (f"{i}.png", b.getvalue(), "image/png")
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/{FLUX}",
                      headers={"Authorization": f"Bearer {os.environ['CF_API_TOKEN']}"}, files=archivos, timeout=180)
    if not r.ok:
        raise SystemExit(f"Cloudflare {r.status_code}: {r.text[:300]}")
    return Image.open(io.BytesIO(base64.b64decode(r.json()["result"]["image"]))).convert("RGB")


def referencia(corto, nombre):
    if nombre == "@remera":
        d = Image.open(RAIZ / f"disenos/cine/{corto}.png").convert("RGBA")
        fondo = Image.new("RGB", d.size, "white")
        fondo.paste(d, mask=d)
        return fondo
    return Image.open(RAIZ / f"cine/{corto}/{nombre}.jpg")


def imagenes(corto, semilla):
    estilo, tomas = CORTOS[corto]
    for nombre, (refs, texto, _) in tomas.items():
        destino = RAIZ / f"cine/{corto}/{nombre}.jpg"
        if not destino.exists():
            destino.parent.mkdir(parents=True, exist_ok=True)
            pedir_imagen(estilo + texto, [referencia(corto, r) for r in refs], semilla).save(destino, quality=93)
            print("imagen", corto, nombre, flush=True)


def videos(corto, segundos=5):
    from gradio_client import Client, handle_file
    cliente = Client("Upsampler/ltx-2-5", token=os.environ.get("HF_TOKEN") or None)
    for nombre, (_, _, movimiento) in CORTOS[corto][1].items():
        destino = RAIZ / f"cine/{corto}/{nombre}.mp4"
        if movimiento and not destino.exists():
            v = cliente.predict(prompt=movimiento, image_path=handle_file(str(destino.with_suffix(".jpg"))), height=1024, width=576, duration_s=segundos,
                                seed=7, decoder="conv", auto_len=False, randomize_seed=False, do_enhance=False, api_name="/generate_video")
            shutil.copy(v["video"] if isinstance(v, dict) else v, destino)
            print("video", corto, nombre, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("que", choices=("imagenes", "videos"))
    ap.add_argument("cortos", nargs="+", choices=CORTOS)
    ap.add_argument("--semilla", type=int, default=7)
    a = ap.parse_args()
    error = 0
    for c in a.cortos:
        try:
            imagenes(c, a.semilla) if a.que == "imagenes" else videos(c)
        except (Exception, SystemExit) as e:  # lo que ya salió se guarda igual
            print(f"::warning::{c}: {e}")
            error = 1
    sys.exit(error)
