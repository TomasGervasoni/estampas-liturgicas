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
        "abuela": ([], f"Character design of {ABUELA}, waist up, plain light background.", None),
        "1-olvido": (["nico"], f"{NICO}, the same man as image 0, jolts upright in his messy bed, hands on his head, eyes wide in comic panic, morning sun through the window blinds, a wall calendar behind him with one day circled in red.", None),
        "2-corre": (["nico"], f"{NICO}, the same man as image 0, sprinting desperately at full speed towards the camera, body leaning forward, mouth open, one foot almost touching the lens, down a steep cobblestone street of colorful old houses in Cordoba Argentina, carrying in one hand a square white paper shopping bag with paper handles, jacaranda petals in the air, low angle wide lens, dynamic pose.",
                    "Stylized 3D animated film. From the first frame the young man is sprinting at full speed straight towards the camera, legs and arms pumping, his open blue shirt flapping, breathing hard with a worried face, the paper bag swinging in his hand. The camera tracks backwards in front of him at the same speed, so the colorful houses and cobblestones rush past. Pink petals fly by. His face stays sharp and consistent."),
        "3-perro": (["nico", "perro"], f"{PERRO}, the same dog as image 1, leaps through the air biting the handle of a white paper shopping bag and snatching it away from the hands of {NICO}, the same man as image 0, who screams in comic shock, street corner, dynamic diagonal composition.",
                    "The dog snatches the bag and runs off to the left, the man stumbles, shouts and starts chasing it, fast whip pan following the dog."),
        "4-feria": (["nico", "perro"], f"Chase through a crowded street vegetable market: {PERRO}, the same dog as image 1, runs in the foreground with a white paper bag in its mouth, behind it {NICO}, the same man as image 0, crashes through a stall, oranges and lettuce flying everywhere, surprised vendors, low angle.",
                    "Stylized 3D animated film. From the first frame the dog gallops happily towards the camera holding the white paper bag in its mouth, ears bouncing. Behind it the young man stumbles through the market stall and runs after the dog with one arm stretched out. Oranges and lettuce fall and bounce on the ground. The vendors shout and wave their arms. The camera tracks backwards at ground level. Faces stay sharp and consistent."),
        "5-salto": (["nico", "perro"], f"{NICO}, the same man as image 0, in the air in a desperate goalkeeper dive over a dusty neighborhood football pitch, arms stretched towards {PERRO}, the same dog as image 1, that runs away on four legs with a white paper bag in its mouth, football goal and kids in jerseys watching with open mouths, dust and sun flare, side view.", None),
        "6-abuela": (["abuela", "nico", "perro", "@remera"], f"Outdoor scene, sunset backyard birthday party, background full of string lights, green grapevine, a table with a birthday cake and blurred guests clapping. Waist up shot of {ABUELA.replace(', floral apron', '')}, the same woman as image 0, in the center close to the camera, laughing with her arms open, wearing a white t-shirt with exactly the colorful printed badge of image 3 big on the chest. Behind her {NICO}, the same man as image 1, messy and exhausted but smiling, hugging {PERRO}, the same dog as image 2.",
                     "Stylized 3D animated film. The grandmother laughs out loud and dances in place, moving her shoulders and open arms with joy. The young man behind her laughs and the dog in his arms wags its tail and licks his cheek. The candle flames flicker and the string lights sway. The colorful print on her white t-shirt stays sharp and unchanged. Slow camera push in."),
    }),
    "truco": (ANIME, {
        "luli": ([], f"Character design of {LULI}, waist up, plain background.", None),
        "cacho": ([], f"Character design of {CACHO}, waist up, plain background.", None),
        "1-club": ([], "Night, exterior of an old Argentine neighborhood social club with a warm lit doorway, wet cobblestone street, plane trees, a parked old bicycle, moths around a street lamp, moody and epic.", None),
        "2-mesa": (["luli", "cacho"], f"{LULI}, the same woman as image 0, and {CACHO}, the same man as image 1, face each other across a small wooden table each holding a fan of three playing cards with plain dark red backs towards the viewer, a few dried beans on the table, a single hanging lamp above, a crowd of neighbors in the shadows, extreme tension, wide low angle.",
                   "Slow dolly in, the hanging lamp swings, dust floats in the light, both players stare at each other without blinking, the crowd holds its breath."),
        "3-ojos": (["cacho"], f"Extreme close up of the eyes of {CACHO}, the same man as image 0, one drop of sweat running down his temple, harsh lamp light.", None),
        "4-ojos": (["luli"], f"Extreme close up of the eyes of {LULI}, the same woman as image 0, confident half smile, harsh lamp light.", None),
        "5-grito": (["luli"], f"{LULI}, the same woman as image 0, stands up slamming one hand on the table and shouting with her mouth wide open, hair blown by the energy, radial speed lines, dramatic red and yellow background.",
                    "1990s cel anime. The young woman slams the table with both hands and yells furiously straight at the camera, her mouth opening wide and moving as she shouts one long word. Her short black hair and green jacket whip in a strong wind. The red and yellow speed lines rush outwards behind her. The camera shakes and pushes in fast to her face."),
        "6-carta": ([], "Extreme close up of a hand slamming one playing card on a wooden table, only the plain dark red patterned back of the card is visible, circular shockwave of dust and light, dried beans jumping in the air, dramatic low angle.", None),
        "7-publico": ([], "A crowd of Argentine neighbors of all ages in an old social club, all with their mouths open and hands on their heads in exaggerated shock, warm lamp light, comic expressions.", None),
        "8-cacho": (["cacho"], f"{CACHO}, the same man as image 0, defeated, eyes shut tight, mouth wide open crying two huge comic fountains of tears, head thrown back, playing cards with plain red backs flying in the air around him, spotlight from above.", None),
        "9-equipo": (["luli", "@remera"], f"Heroic team pose: {LULI}, the same woman as image 0 but without the jacket, in the center with her hands on her hips, beside her a chubby bearded man and a grey haired woman, all three wearing identical white t-shirts with exactly the colorful printed badge of image 1 on the chest, wind, sunrise behind them, low angle, the printed t-shirts clearly visible.",
                     "1990s cel anime. The three teammates stand proud in a heroic pose while a strong wind moves their hair and the fabric of their t-shirts. The woman in the center lifts her chin and slowly smiles with confidence. Clouds drift and golden sun rays sweep behind them. The colorful prints on the white t-shirts stay sharp and unchanged. Slow camera push in from below."),
    }),
}


CIERRE = "Pedí la tuya en la bio. Hacemos tu diseño personalizado."
# toma: (quién, matiz, frase); N es la narradora
VOCES = {
    "abuela": {"1-olvido": ("Nieto", "aterrado, se acaba de acordar", "¡El cumple de la abuela!"),
               "3-perro": ("Nieto", "gritando desesperado", "¡Ey! ¡La remera no!"),
               "6-abuela": ("Abuela", "feliz, muerta de risa", "¡Obvio que mando yo!"),
               "remate": ("N", "cálida y divertida", "Hay regalos que valen la corrida."),
               "placa": ("N", "cálida y divertida", CIERRE)},
    "truco": {"1-club": ("N", "tensa, como tráiler de película", "Final de truco en el club del barrio."),
              "2-mesa": ("Padre", "desafiante, grave", "¡Truco!"),
              "5-grito": ("Amiga", "gritando con toda la furia", "¡Quiero retruco!"),
              "8-cacho": ("Padre", "llorando desconsolado", "¡Quince años invicto!"),
              "9-equipo": ("N", "épica", "Los campeones no se improvisan. Se estampan."),
              "placa": ("N", "épica y simpática", CIERRE)},
}


def voces(corto):
    import publicar
    from contenido import NARRADORA, PERSONAJES
    filas = VOCES[corto]
    return dict(zip(filas, publicar.locutar([(((NARRADORA if q == "N" else PERSONAJES[q])[0], matiz), frase) for q, matiz, frase in filas.values()])))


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


def videos(corto, solo, segundos=3):
    from gradio_client import Client, handle_file
    print("con cuenta de Hugging Face" if os.environ.get("HF_TOKEN") else "sin cuenta de Hugging Face")
    cliente = Client("Upsampler/ltx-2-5", token=os.environ.get("HF_TOKEN") or None)
    for nombre, (_, _, movimiento) in CORTOS[corto][1].items():
        destino = RAIZ / f"cine/{corto}/{nombre}.mp4"
        if movimiento and solo in ("", nombre) and not destino.exists():
            v = cliente.predict(prompt=movimiento, image_path=handle_file(str(destino.with_suffix(".jpg"))), height=1344, width=768, duration_s=segundos,
                                seed=7, decoder="conv", auto_len=False, randomize_seed=False, do_enhance=False, api_name="/generate_video")
            shutil.copy(v["video"] if isinstance(v, dict) else v, destino)
            print("video", corto, nombre, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("que", choices=("imagenes", "videos", "voces"))
    ap.add_argument("cortos", nargs="+", help="abuela, o abuela/3-perro para un solo video")
    ap.add_argument("--semilla", type=int, default=7)
    a = ap.parse_args()
    error = 0
    for c, _, solo in (x.partition("/") for x in a.cortos):
        try:
            imagenes(c, a.semilla) if a.que == "imagenes" else voces(c) if a.que == "voces" else videos(c, solo)
        except (Exception, SystemExit) as e:  # lo que ya salió se guarda igual
            print(f"::warning::{c}: {e}")
            error = 1
    sys.exit(error)
