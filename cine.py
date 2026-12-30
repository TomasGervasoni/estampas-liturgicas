"""Cortos con look de película a partir de un guion corto (guiones/<nombre>.json), todo con servicios gratis:
imágenes con FLUX.2 klein (Cloudflare), movimiento con LTX 2.5 (Hugging Face), voces de publicar.py y montaje propio.
Cada pieza se pide una sola vez y queda en cine/<nombre>/, así rehacer el montaje no gasta cupo.

    python cine.py hacer NOMBRE [--publicar]          todo de punta a punta
    python cine.py hacer NOMBRE --idea "una idea"     además escribe el guion (Gemini, gratis)
    python cine.py seguir --publicar                  el de todos los días: termina el que quedó a medias o inventa uno nuevo
"""
import argparse
import base64
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import requests
from PIL import Image

RAIZ = Path(__file__).parent
FLUX = "@cf/black-forest-labs/flux-2-klein-4b"
W, H, FPS = 1080, 1920, 60  # se compone a 1080 y se guarda a 720
CLIP = (448, 768)  # chico a propósito: con el mismo cupo salen casi el doble de segundos
SIN_TEXTO = "vertical composition. No text, no captions, no logos. "
ESTILOS = {
    "peli": ("Still frame from a stylized 3D animated feature film, painterly brushstroke textures, graphic shapes, expressive faces, rich color, golden hour light with long shadows, cinematic lens, depth of field, " + SIN_TEXTO,
             "Stylized 3D animated film. "),
    "anime": ("Still frame from a 1990s hand-painted cel anime film, bold ink lines, hard two-tone cel shading, painted gouache background, film grain, slightly faded colors, dramatic low key lighting, " + SIN_TEXTO,
              "1990s cel anime. "),
}
NITIDO = " Faces and the colorful print on the t-shirts stay sharp and unchanged."
CIERRE = "Pedí la tuya en la bio"
EFECTOS = ("empuje", "aleja", "temblor", "ojos", "contra", "impacto", "lampara")
VIDEOS_POR_DIA = 6  # lo que da una cuenta gratis de Hugging Face con clips de 5 segundos


# ---------- Guion ----------
def leer(nombre):
    g = json.loads((RAIZ / f"guiones/{nombre}.json").read_text(encoding="utf-8"))
    validar(g)
    return g


def dichos(toma):
    d = toma.get("dice") or []
    return [d] if d and isinstance(d[0], str) else d


def validar(g):
    ids = [t["id"] for t in g["tomas"]]
    assert g["estilo"] in ESTILOS and list((RAIZ / "musica/cine").glob(f"{g['musica']}_*")), "estilo o música que no existe"
    assert len(set(ids)) == len(ids) and g["golpe"] in ids and all(re.fullmatch(r"[a-z0-9-]+", i) for i in ids), "ids repetidos o mal escritos, o golpe que no existe"
    assert len(g["estampa"]) == 4 and g["estampa"][3] in range(4) and len(g["otras"]) == 2, "estampa mal armada"
    assert any("{remera}" in t["imagen"] for t in g["tomas"]), "en ninguna toma se ve la remera"
    assert sum(bool(t.get("mueve")) for t in g["tomas"]) <= 8, "demasiadas tomas: el cupo no alcanza"
    for t in g["tomas"]:
        nombres = set(re.findall(r"{(\w+)}", t["imagen"]))
        assert nombres <= {*g["elenco"], "remera"}, f"{t['id']}: personaje que no está en el elenco"
        assert len(nombres) <= 4, f"{t['id']}: como mucho 4 referencias por imagen"
        assert t.get("efecto", "empuje") in EFECTOS, f"{t['id']}: efecto que no existe"
        assert all(q == "N" or q in g["elenco"] for q, _, _ in dichos(t)), f"{t['id']}: habla alguien que no está en el elenco"
        assert all(q == "N" or g["elenco"][q][0] in ("hombre", "mujer", "señor", "señora") for q, _, _ in dichos(t)), f"{t['id']}: falta el tipo de voz"


def tendencias():
    """Lo más buscado hoy en Argentina (Google Trends, gratis). Si no responde, se sigue sin eso."""
    try:
        r = requests.get("https://trends.google.com/trending/rss?geo=AR", timeout=20, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        return ", ".join(re.findall(r"<title>([^<]+)</title>", r.text)[1:16])
    except Exception as e:
        print(f"::warning::Sin tendencias: {e!r}"[:200])
        return ""


def escribir(nombre, idea=""):
    """Guion nuevo a partir de una idea (o de ninguna: la inventa), siguiendo el formato de los que ya funcionaron."""
    from datetime import date
    hechos = "; ".join(json.loads(f.read_text(encoding="utf-8"))["gancho"] for f in sorted((RAIZ / "guiones").glob("*.json"))[-25:])
    idea = idea or f"inventala vos: una situación muy argentina y cotidiana donde un grupo, una familia o un oficio termina con su remera personalizada. Hoy es {date.today():%d/%m/%Y}: si hay una fecha especial cerca, aprovechala. Lo más buscado hoy en Argentina: {tendencias()}. Usá algo de ahí solo si da para una situación graciosa y sin nombrar a nadie; ignorá política, tragedias, famosos, clubes y marcas. Ya hicimos, no repitas: {hechos}"
    ejemplo = (RAIZ / "guiones/abuela-2.json").read_text(encoding="utf-8")
    pedido = f"""Sos guionista de cortos cómicos y cinematográficos de 20 a 25 segundos para Town Estilo Urbano, marca de remeras personalizadas de Córdoba, Argentina.
Escribí un guion NUEVO con esta idea: {idea}
Devolvé solo un JSON con la misma forma que este ejemplo:
{ejemplo}
Reglas:
- 5 o {VIDEOS_POR_DIA} tomas y TODAS llevan "mueve". Gancho fuerte en la primera, problema que crece, remate gracioso, y en la última los personajes con la remera blanca puesta: esa toma dice "wearing {{remera}}", de la cintura para arriba, mirando a cámara y con las manos lejos del pecho.
- "imagen" y "mueve" en inglés. "imagen": el primer cuadro, muy visual, con la acción ya empezada, sin textos escritos. "mueve": un párrafo de 40 a 70 palabras que arranca con "From the first frame", con UNA acción continua, clara y posible, qué hace cada uno y cómo se mueve la cámara (siempre se mueve). Nada de cortes, giros imposibles ni objetos que aparecen de golpe. Nombrá a los personajes solo con llaves en "imagen"; como mucho 4 llaves por toma. No uses "efecto" ni "foco".
- "dice" en español rioplatense, frases de 2 a 7 palabras; hablan N (narradora) y hasta dos personajes más. Elenco: "hombre", "mujer", "señor" o "señora" (mayores), o "" si no habla.
- "estilo": peli o anime, el que mejor le quede. "musica": persecucion (divertida) o duelo (tensa). "golpe": id de la toma donde explota la música, entre la 2 y la 5.
- "gancho": 3 a 7 palabras que den ganas de mirar; también va gigante en la portada.
- "estampa": [cinta de hasta 12 letras, arriba en mayúsculas hasta 10, abajo en mayúsculas hasta 14, color 0 a 3]. "otras": dos cintas distintas.
- Personajes originales. Nada de marcas, famosos, clubes, personajes conocidos, política, violencia, alcohol ni nada sexual."""
    for modelo in ("gemini-flash-latest", "gemini-flash-lite-latest", "@cf/meta/llama-3.3-70b-instruct-fp8-fast") * 2:  # si uno está saturado o entrega algo roto, sigue el otro
        try:
            if modelo.startswith("@cf"):
                r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/{modelo}", headers={"Authorization": f"Bearer {os.environ['CF_API_TOKEN']}"},
                                  json={"messages": [{"role": "user", "content": pedido}], "max_tokens": 4000}, timeout=180)
                r.raise_for_status()
                texto = r.json()["result"]["response"]
            else:
                r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent", headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                                  json={"contents": [{"parts": [{"text": pedido}]}], "generationConfig": {"responseMimeType": "application/json"}}, timeout=180)
                r.raise_for_status()
                texto = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
            g = texto if isinstance(texto, dict) else json.loads(texto[texto.index("{"):texto.rindex("}") + 1])
            validar(g)
        except Exception as e:
            print(f"::warning::Guion de {modelo} descartado: {e!r}"[:400])
            continue
        print("guion de", modelo, flush=True)
        (RAIZ / f"guiones/{nombre}.json").write_text(json.dumps(g, ensure_ascii=False, indent=1), encoding="utf-8")
        return
    raise SystemExit("No salió un guion válido.")


# ---------- Imágenes, movimiento y voces ----------
def estampas(g):
    import estampa
    cinta, arriba, abajo, color = g["estampa"]
    return [estampa.png(c, arriba, abajo, k % 4) for c, k in ((cinta, color), (g["otras"][0], color + 3), (g["otras"][1], color + 2))]


def pedir_imagen(texto, refs, semilla, ancho=768, alto=1344):
    archivos = {"prompt": (None, texto), "width": (None, str(ancho)), "height": (None, str(alto)), "seed": (None, str(semilla))}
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


def mirar(pregunta, fotos):
    """Le muestra imágenes a Gemini (gratis) y devuelve su respuesta JSON, o None si no contesta."""
    partes = [{"text": pregunta}]
    for f in fotos:
        b = io.BytesIO()
        f = f.convert("RGB")
        f.thumbnail((640, 640))
        f.save(b, "JPEG", quality=85)
        partes.append({"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(b.getvalue()).decode()}})
    for modelo in ("gemini-flash-lite-latest", "gemini-flash-latest"):
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent", headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                              json={"contents": [{"parts": partes}], "generationConfig": {"responseMimeType": "application/json"}}, timeout=60)
            r.raise_for_status()
            return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        except Exception:
            continue
    return None


def imagenes(g, carpeta, semilla=7):
    """Primero la ficha de cada personaje; después cada toma usa esas fichas de referencia, para que siempre sean los mismos."""
    estilo = ESTILOS[g["estilo"]][0]
    pedidos = {n: ([], f"Full body character design of {d}, plain light background.") for n, (_, d) in g["elenco"].items()}
    for t in g["tomas"]:
        refs = list(dict.fromkeys(re.findall(r"{(\w+)}", t["imagen"])))
        def nombrar(m):
            i = refs.index(m[1])
            return f"a white t-shirt with exactly the colorful printed badge of image {i} big on the chest" if m[1] == "remera" else f"{g['elenco'][m[1]][1]} (the same character as image {i})"
        pedidos[t["id"]] = (refs, re.sub(r"{(\w+)}", nombrar, t["imagen"]))
    for nombre, (refs, texto) in pedidos.items():
        destino = carpeta / f"{nombre}.jpg"
        if destino.exists():
            continue
        fuentes = []
        for r in refs:
            if r == "remera":
                d = estampas(g)[0]
                fuentes.append(Image.new("RGB", d.size, "white"))
                fuentes[-1].paste(d, mask=d)
            else:
                fuentes.append(Image.open(carpeta / f"{r}.jpg"))
        # las imágenes salen casi gratis y el video no: se prueban varias y solo se anima la mejor
        for vuelta in range(3):
            opciones = [pedir_imagen(estilo + texto, fuentes, semilla + 10 * vuelta + i) for i in range(1 if nombre in g["elenco"] else 2)]
            fallo = mirar(f"""These {len(opciones)} images are candidates for one film shot described as: "{texto}". Pick the one that shows the action most clearly, with correct anatomy, the right objects and no written text except the t-shirt badge.
Answer JSON {{"mejor": index starting at 0, "nota": 1 to 10}}. Give 4 or less if it has extra limbs or people, broken objects, a missing main character or a different action.""", opciones) or {}
            elegida = opciones[fallo["mejor"] if fallo.get("mejor") in range(len(opciones)) else 0]
            elegida.save(destino, quality=93)
            if fallo.get("nota", 10) > 4:
                break
        print("imagen", nombre, fallo.get("nota", "sin nota"), flush=True)


def leer_clip(archivo):
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", archivo, "-an", "-vf", f"scale={CLIP[0]}:{CLIP[1]}:flags=area", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(crudo, np.uint8).reshape(-1, CLIP[1], CLIP[0], 3)


def poses(c):
    """Cuadros que muestran algo nuevo. El anime repite cada dibujo 2 o 3 veces: esas repeticiones son las que se ven trabadas."""
    d = np.abs(np.diff(c[:, ::4, ::4].astype(np.int16), axis=0)).mean((1, 2, 3))
    nuevas = [0]
    for i, v in enumerate(d, 1):
        if v >= .4 * np.percentile(d[max(0, i - 5):i + 4], 80) or i == len(c) - 1:
            nuevas.append(i)
    return np.array(nuevas), d


def arranque(d, desde=0):
    """Primer cuadro donde hay movimiento de verdad: los clips a veces empiezan quietos."""
    ritmo = np.convolve(d, np.ones(6) / 6, "same")
    return max(desde, int(np.argmax(ritmo > max(.8, .12 * np.median(ritmo[len(ritmo) // 2:])))))


def sirve(archivo, toma):
    c = leer_clip(archivo)
    d = poses(c)[1]
    if len(c) - arranque(d) < 50 or np.median(d) < .5:
        return "casi no se mueve"
    v = mirar(f"""These are 5 frames in order from one short animated shot: "{toma['mueve']}". Answer JSON {{"nota": 1 to 10}} for how clean it is.
Give 3 or less only if it is clearly broken: a face melts, a body splits or merges, or a character turns into another one. Motion blur is fine.""", [Image.fromarray(c[i][..., ::-1]) for i in np.linspace(0, len(c) - 1, 5).astype(int)]) or {}
    return "deforme" if v.get("nota", 10) <= 3 else ""


def videos(g, carpeta):
    faltan = [t for t in g["tomas"] if t.get("mueve") and not (carpeta / f"{t['id']}.mp4").exists()]
    if not faltan:
        return
    from gradio_client import Client, handle_file
    try:
        cliente = Client("Upsampler/ltx-2-5", token=os.environ.get("HF_TOKEN") or None)
        for t in sorted(faltan, key=lambda t: "{remera}" not in t["imagen"]):
            intento = carpeta / f"{t['id']}.intentos"
            n = int(intento.read_text()) if intento.exists() else 0
            v = cliente.predict(prompt=ESTILOS[g["estilo"]][1] + t["mueve"] + NITIDO, image_path=handle_file(str(carpeta / f"{t['id']}.jpg")), height=CLIP[1], width=CLIP[0],
                                duration_s=5, seed=7 + n, decoder="conv", auto_len=False, randomize_seed=False, do_enhance=False, api_name="/generate_video")
            v = v["video"] if isinstance(v, dict) else v
            falla = sirve(v, t) if n < 1 else ""  # una sola segunda oportunidad, para no quemar el cupo
            intento.write_text(str(n + 1))
            if not falla:
                shutil.copy(v, carpeta / f"{t['id']}.mp4")
            print("video", t["id"], falla or "bien", flush=True)
    except Exception as e:  # sin cupo por hoy: lo hecho queda y la próxima corrida sigue desde ahí
        print(f"::warning::Quedan tomas sin video: {str(e)[:300]}")


def apurar(archivo, x, hz, frase, letras=14):
    """Acelera la frase hasta `letras` por segundo, como mucho un 25%."""
    ritmo = min(1.25, letras * len(x) / hz / len(frase))
    if ritmo > 1.03:
        x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", archivo, "-af", f"atempo={ritmo:.3f}", "-f", "f32le", "-ac", "1", "-ar", str(hz), "-"], capture_output=True, check=True).stdout, np.float32)
    return np.asarray(x, np.float32)


def voces(g):
    """[(id de toma, frase, muestras, hz)] en orden; las frases lentas se aceleran un poco."""
    import publicar
    from contenido import NARRADORA, PERSONAJES
    banco = {"hombre": "Nieto", "mujer": "Amiga", "señor": "Padre", "señora": "Abuela"}
    quien = {n: PERSONAJES[banco[tipo]][0] for n, (tipo, _) in g["elenco"].items() if tipo}
    filas = [(t["id"], *d) for t in g["tomas"] for d in dichos(t)] + [("placa", "N", "cálida y simpática", f"{CIERRE}. {publicar.PROPIO}.")]
    audio = publicar.locutar([((NARRADORA[0] if q == "N" else quien[q], matiz), frase) for _, q, matiz, frase in filas])
    salida = []
    for (donde, _, _, frase), (archivo, x, hz) in zip(filas, audio):
        salida.append((donde, frase, apurar(archivo, x, hz, frase), hz))
    return salida


# ---------- Montaje ----------
def suave(x):
    x = min(1, max(0, x))
    return x * x * (3 - 2 * x)


def pegar(cuadro, rgba, x=0, y=0, alfa=1.):
    """Pega una imagen BGRA sin premultiplicar, recortada a lo que entra en el cuadro."""
    a, b = max(0, x), max(0, y)
    c, d = min(W, x + rgba.shape[1]), min(H, y + rgba.shape[0])
    if c > a and d > b:
        s = rgba[b - y:d - y, a - x:c - x]
        m = s[..., 3:].astype(np.float32) * (alfa / 255)
        z = cuadro[b:d, a:c]
        z[:] = (z * (1 - m) + s[..., :3] * m).astype(np.uint8)


def de_cairo(sup):
    a = np.frombuffer(bytes(sup.get_data()), np.uint8).reshape(sup.get_height(), -1, 4)[:, :sup.get_width()].copy()
    m = np.maximum(a[..., 3:], 1).astype(np.float32)
    a[..., :3] = np.minimum(255, a[..., :3] * 255. / m).astype(np.uint8)
    return a


def de_pil(im):
    return np.asarray(im.convert("RGBA"))[..., [2, 1, 0, 3]].copy()


def llenar(im):
    """A 1080x1920 sin deformar, con un poco de nitidez para compensar la ampliación."""
    import cv2
    k = max(W / im.shape[1], H / im.shape[0])
    im = cv2.resize(im, (round(im.shape[1] * k), round(im.shape[0] * k)), interpolation=cv2.INTER_CUBIC)
    y, x = (im.shape[0] - H) // 2, (im.shape[1] - W) // 2
    im = im[y:y + H, x:x + W]
    return cv2.addWeighted(im, 1.45, cv2.GaussianBlur(im, (0, 0), 1.8), -.45, 0)


def cuadros_video(archivo, desde, seg):
    """El clip a FPS reales: se descartan los cuadros repetidos y RIFE inventa los intermedios. Si sobra clip, corre hasta un 25% más rápido, que da más energía."""
    from rife_ncnn_vulkan_python import Rife
    c = leer_clip(archivo)
    nuevas, d = poses(c)
    inicio = arranque(d, round(desde * 24))
    n, largo = round(seg * FPS), len(c) - 1 - inicio
    paso = min(1.25 * 24 / FPS, largo / n)
    red, hechos = Rife(gpuid=-1, model=str(RAIZ / "rife" / "rife-v4.6"), num_threads=os.cpu_count(), width=CLIP[0], height=CLIP[1]), []
    for i in range(n):
        x = inicio + i * paso
        k = min(len(nuevas) - 2, max(0, int(np.searchsorted(nuevas, x, "right")) - 1))
        a, b = nuevas[k], nuevas[k + 1]
        u = round(float(np.clip((x - a) / (b - a), 0, 1)), 3)
        if d[b - 1] > 60:  # corte de escena adentro del clip: no se mezcla
            u = round(u)
        hechos.append(c[a] if u <= .02 else c[b] if u >= .98 else np.asarray(red.process_cv2(c[a], c[b], u)).copy())
    return hechos


def calcar(chicos, diseno):
    """La IA deforma las letras al mover la remera: se borra esa estampa y se pone la real, siguiendo el movimiento y la luz de la tela."""
    import cv2
    d = de_pil(diseno.crop(diseno.getbbox()))
    d = cv2.resize(d, (360, 360 * d.shape[0] // d.shape[1]), interpolation=cv2.INTER_AREA)
    a = d[..., 3:].astype(np.float32) / 255
    plano = cv2.cvtColor((d[..., :3] * a + 255 * (1 - a)).astype(np.uint8), cv2.COLOR_BGR2GRAY)
    gris0 = cv2.cvtColor(llenar(chicos[0]), cv2.COLOR_BGR2GRAY)
    sift = cv2.SIFT_create(4000)
    (kd, dd), (kf, df) = sift.detectAndCompute(plano, None), sift.detectAndCompute(gris0, None)
    buenos = [p for p, q in cv2.BFMatcher().knnMatch(dd, df, k=2) if p.distance < .78 * q.distance]
    if len(buenos) < 8:
        print("::warning::No encontré la estampa en la toma; queda la de la IA.")
        yield from map(llenar, chicos)
        return
    m, ok = cv2.estimateAffinePartial2D(np.float32([kd[p.queryIdx].pt for p in buenos]), np.float32([kf[p.trainIdx].pt for p in buenos]), ransacReprojThreshold=6)
    if m is None or ok.sum() < 7:
        print("::warning::No encontré la estampa en la toma; queda la de la IA.")
        yield from map(llenar, chicos)
        return
    # sigue los puntos de la estampa cuadro a cuadro
    m, camino = np.vstack([m, [0, 0, 1]]), []
    antes = gris0
    for k, chico in enumerate(chicos):
        gris = cv2.cvtColor(llenar(chico), cv2.COLOR_BGR2GRAY)
        if k:
            zona = cv2.warpAffine((d[..., 3] > 0).astype(np.uint8), m[:2], (W, H), flags=cv2.INTER_NEAREST)
            p = cv2.goodFeaturesToTrack(antes, 300, .01, 6, mask=zona)
            if p is not None:
                q, va, _ = cv2.calcOpticalFlowPyrLK(antes, gris, p, None, winSize=(31, 31), maxLevel=4)
                r, vuelve, _ = cv2.calcOpticalFlowPyrLK(gris, antes, q, None, winSize=(31, 31), maxLevel=4)
                bien = (va & vuelve).ravel().astype(bool) & (np.linalg.norm((p - r).reshape(-1, 2), axis=1) < 1.5)
                paso = cv2.estimateAffinePartial2D(p[bien], q[bien], ransacReprojThreshold=2)[0] if bien.sum() >= 8 else None
                if paso is not None:
                    m = np.vstack([paso, [0, 0, 1]]) @ m
        antes = gris
        camino.append(m[:2].copy())
    camino = np.array(camino)
    peso = np.hanning(13)[1:-1] / np.hanning(13).sum()
    bordes = np.pad(camino, ((5, 5), (0, 0), (0, 0)), "edge")
    camino = sum(p * bordes[i:i + len(camino)] for i, p in enumerate(peso)).astype(np.float32)
    borrar = cv2.dilate(d[..., 3], cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (47, 41)))
    for chico, m in zip(chicos, camino):
        c = llenar(chico)
        zona = cv2.warpAffine(borrar, m, (W, H), flags=cv2.INTER_LINEAR)
        baja = cv2.resize(c, (W // 4, H // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
        libre = 1 - cv2.dilate(cv2.resize(zona, (W // 4, H // 4)), np.ones((3, 3))).astype(np.float32)[..., None] / 255
        tela = cv2.GaussianBlur(baja * libre, (0, 0), 14) / np.maximum(cv2.GaussianBlur(libre, (0, 0), 14)[..., None], 1e-4)
        tela = cv2.resize(tela, (W, H), interpolation=cv2.INTER_LINEAR)
        z = cv2.GaussianBlur(zona, (0, 0), 3).astype(np.float32)[..., None] / 255
        s = cv2.warpAffine(d, m, (W, H), flags=cv2.INTER_AREA).astype(np.float32)
        q = s[..., 3:] / 255
        limpio = c * (1 - z) + tela * z
        luz = np.clip(tela / 245, 0, 1.05)
        yield np.clip(limpio * (1 - q) + s[..., :3] * luz * q, 0, 255).astype(np.uint8)


def rayos(n, semilla, centro):
    """Líneas de velocidad de anime, hacia el centro."""
    import cv2
    azar, m = np.random.default_rng(semilla), np.zeros((H, W), np.uint8)
    for _ in range(n):
        a, g = azar.uniform(0, 2 * np.pi), azar.uniform(.002, .012)
        r = azar.uniform(620, 1000)
        p = [(centro[0] + np.cos(a + s) * R, centro[1] + np.sin(a + s) * R) for s, R in ((0, r), (-g, 2300), (g, 2300))]
        cv2.fillPoly(m, [np.int32(p)], 255, cv2.LINE_AA)
    return m


def cuadros_imagen(ruta, toma, seg, estilo, otra=None):
    import cv2
    im = llenar(cv2.imread(str(ruta)))
    grande = cv2.resize(im, None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)
    fx, fy = toma.get("foco", (.5, .42))
    efecto, n, azar = toma.get("efecto", "empuje"), round(seg * FPS), np.random.default_rng(5)
    lineas = [rayos(90, s, (fx * W, fy * H)) for s in range(3)] if estilo == "anime" and efecto in ("temblor", "impacto") else []
    polvo = azar.uniform(0, 1, (46, 5))
    desde, hasta = {"empuje": (1.02, 1.2), "aleja": (1.45, 1.03), "temblor": (1.1, 1.24), "ojos": (2.0, 2.25), "contra": (2.0, 2.2), "impacto": (1.55, 1.12), "lampara": (1.03, 1.16)}[efecto]

    def tomar(fuente, k, x, y, w=W, h=H, giro=0.):
        """Ventana de w x h centrada en (x, y), sin salirse de la imagen."""
        x, y = np.clip(x, w / 2 / k, W - w / 2 / k), np.clip(y, h / 2 / k, H - h / 2 / k)
        m = cv2.getRotationMatrix2D((x * 1.5, y * 1.5), giro, k / 1.5)
        m[:, 2] += (w / 2 - x * 1.5, h / 2 - y * 1.5)
        return cv2.warpAffine(fuente, m, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)

    if efecto == "contra":  # duelo de miradas: media pantalla cada uno
        fuente2 = cv2.resize(llenar(cv2.imread(str(otra))), None, fx=1.5, fy=1.5, interpolation=cv2.INTER_CUBIC)
    for i in range(n):
        t, u = i / FPS, i / max(1, n - 1)
        p = 1 - (1 - u) ** 3 if efecto in ("aleja", "impacto") else suave(u) * .35 + u * .65
        k = desde + (hasta - desde) * p
        golpe = {"temblor": 7, "impacto": 46 * np.exp(-6 * t), "ojos": 2.5, "contra": 3}.get(efecto, 0)
        dx, dy = golpe * (.6 * np.sin(t * 23) + .4 * np.sin(t * 37 + 1)), golpe * (.6 * np.sin(t * 27 + 2) + .4 * np.sin(t * 41))
        if efecto == "contra":
            corre = 160 * (1 - suave(t / .22))
            c = np.vstack([tomar(fuente2, k, fx * W - corre + 14 * u, fy * H + dy, W, H // 2), tomar(grande, k, fx * W + corre - 14 * u, fy * H + dy, W, H // 2)])
            cv2.line(c, (-20, H // 2 + 46), (W + 20, H // 2 - 46), (255, 255, 255), 16, cv2.LINE_AA)
        else:
            c = tomar(grande, k, W / 2 + (fx * W - W / 2) * (p if desde < hasta else 1) + dx, H / 2 + (fy * H - H / 2) * (p if desde < hasta else 1) + dy, giro=.5 * np.sin(t * 1.3))
        if efecto == "lampara":  # la lámpara se hamaca y la luz se mueve con ella
            x = W * (.5 + .22 * np.sin(t * 3.1))
            yy, xx = np.mgrid[0:H // 8, 0:W // 8]
            luz = .5 + .72 * np.exp(-(((xx * 8 - x) / 520) ** 2 + ((yy * 8 - H * .5) / 760) ** 2))
            c = np.clip(c * cv2.resize(luz.astype(np.float32), (W, H))[..., None], 0, 255).astype(np.uint8)
        for q, (x, y, v, r, f) in enumerate(polvo):  # polvo en el aire
            X, Y = int((x + .04 * np.sin(t * 1.2 + f * 6)) * W), int(((y - t * (.02 + .05 * v)) % 1) * H)
            z = c[max(0, Y - 9):Y + 9, max(0, X - 9):X + 9]
            if z.size and q < (46 if estilo == "peli" else 26):
                capa = z.copy()
                cv2.circle(capa, (min(9, X), min(9, Y)), 2 + int(3 * r), (190, 232, 255), -1, cv2.LINE_AA)
                cv2.addWeighted(capa, .28 + .3 * f, z, .72 - .3 * f, 0, z)
        if lineas:
            m = lineas[int(t * 12) % 3][..., None].astype(np.float32) / 255 * .8
            c = (c * (1 - m) + (255 if efecto == "impacto" else 20) * m).astype(np.uint8)
        if efecto == "impacto" and t < .1:
            c = 255 - c if .034 < t < .07 else np.full_like(c, 250)
        yield c


def cuadros_placa(g, fondo, seg):
    """Cierre: las prendas con la estampa y los textos de venta, sobre el último cuadro desenfocado."""
    import cv2
    import publicar
    fondo = cv2.resize(cv2.GaussianBlur(cv2.resize(fondo, (W // 6, H // 6)), (0, 0), 7), (W, H), interpolation=cv2.INTER_CUBIC)
    fondo = (fondo * .5).astype(np.uint8)
    d, otra1, otra2 = estampas(g)
    def pieza(i, color="#FFFFFF"):
        im = publicar.placa_final(d, W, H, CIERRE, None, [otra1, otra2], i, color, "#FFF7E6")
        x, y, *_ = caja = im.getbbox()
        return de_pil(im.crop(caja)), x, y
    prendas, textos, frentes = [pieza(0), pieza(1)], [pieza(i) for i in range(3, 7)], [pieza(2, c) for c in ("#FFFFFF", "#1F3A5F", "#7A1F2B")]
    def entra(c, p, t, dx=0, dy=0, k0=.0):
        if t <= 0:
            return
        im, x, y = p
        r = 1 - np.exp(-7 * t) * np.cos(11 * t)
        k = max(.02, k0 + (1 - k0) * r)
        chico = im if abs(k - 1) < .004 else cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_LINEAR)
        pegar(c, chico, int(x + im.shape[1] / 2 - chico.shape[1] / 2 + dx), int(y + im.shape[0] / 2 - chico.shape[0] / 2 + dy), min(1, t * 8))
    for i in range(round(seg * FPS)):
        t, c = i / FPS, fondo.copy()
        for j, p in enumerate(prendas):
            entra(c, p, t - .3 - .12 * j, dy=9 * np.sin(2 * t + j * 2))
        v = max(0, t - 1.3) / .9
        entra(c, frentes[int(v) % 3], t - .08 if v < 1 else .25 + (v % 1) * .9, dy=7 * np.sin(2.2 * t), k0=0 if v < 1 else .86)
        for j, p in enumerate(textos):
            entra(c, p, t - .55 - .13 * j, k0=.7)
        yield c


def efectos_sonoros(marcas, total, hz=48000):
    """Golpes, latidos y barridos, sintetizados. marcas: [(segundo, cuál)]"""
    azar, m = np.random.default_rng(2), np.zeros(int(total * hz) + hz * 2, np.float32)
    def t(d): return np.arange(int(d * hz)) / hz
    def aire(d): return np.convolve(azar.normal(size=int(d * hz)), np.ones(12) / 12, "same")
    for s, cual in marcas:
        if cual == "impacto":
            q = t(1.4); x = np.tanh(3 * np.sin(2 * np.pi * (38 * q + 3 * (1 - np.exp(-q * 30)))) * np.exp(-q * 3.2)) * .9 + aire(1.4) * np.exp(-q * 9) * 1.2
        elif cual == "latido":
            q = t(.6); x = sum(np.where(q > a, np.sin(2 * np.pi * 52 * (q - a)) * np.exp(-(q - a) * 16), 0) for a in (0, .2)) * .9
        else:  # barrido, termina justo en el corte
            q = t(.35); x = aire(.35) * (q / .35) ** 2 * .7; s = max(0, s - .33)
        i = int(s * hz)
        m[i:i + len(x)] += x[:len(m) - i].astype(np.float32)
    return m


def mezclar(tmp, musica, golpe, marcas, voces, reloj, destino):
    """Une tmp/mudo.mp4 con la música (su golpe cae en el segundo `golpe`), los efectos y las voces [(segundo, muestras, hz)]."""
    import soundfile
    soundfile.write(tmp / "fx.wav", np.clip(efectos_sonoros(marcas, reloj) * .5, -1, 1)[:, None].repeat(2, 1), 48000)
    pista = np.zeros(int((reloj + 1) * 48000), np.float32)
    for s, x, hz in voces:
        y = np.interp(np.arange(0, len(x), hz / 48000), np.arange(len(x)), x)
        y *= .16 / max(1e-6, np.sqrt(np.mean(y[np.abs(y) > .02] ** 2)))  # todas las voces al mismo volumen
        i = int(s * 48000)
        pista[i:i + len(y)] += y[:len(pista) - i]
    soundfile.write(tmp / "voz.wav", np.tanh(pista)[:, None].repeat(2, 1), 48000)
    archivo = next((RAIZ / "musica/cine").glob(f"{musica}_*"))
    corre = float(archivo.stem.split("_")[1]) - golpe
    entrada = f"atrim=start={corre:.3f},asetpts=PTS-STARTPTS" if corre >= 0 else f"adelay={int(-corre * 1000)}:all=1"
    filtros = (f"[1:a]{entrada},apad,volume=.55,afade=t=in:d=0.15,afade=t=out:st={reloj - 1.2:.2f}:d=1.2[m];[2:a]asplit[v][k];[m][k]sidechaincompress=threshold=.03:ratio=5:attack=8:release=260[mm];"
               "[mm][v][3:a]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,aformat=channel_layouts=stereo[a]")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp / "mudo.mp4", "-i", archivo, "-i", tmp / "voz.wav", "-i", tmp / "fx.wav", "-filter_complex", filtros, "-map", "0:v", "-map", "[a]", "-t", f"{reloj:.3f}",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", destino], check=True)


def armar(nombre):
    import cv2
    import publicar
    g, carpeta = leer(nombre), RAIZ / f"cine/{nombre}"
    por_toma = {}
    for donde, frase, x, hz in voces(g):
        por_toma.setdefault(donde, []).append((frase, x, hz))
    tomas, linea, reloj = [*g["tomas"], {"id": "placa"}], [], 0.
    for t in tomas:
        s, dentro = .22, []
        for frase, x, hz in por_toma.get(t["id"], []):
            dentro.append((s, frase, x, hz))
            s += len(x) / hz + .22
        minimo = t.get("seg", 3.5 if t.get("mueve") else 2.2) if t["id"] != "placa" else 4.2
        seg = round(max(minimo, s + (.6 if t["id"] == "placa" else 0) if dentro else minimo) * FPS) / FPS
        linea.append((t, reloj, seg, dentro))
        reloj += seg
    grano = [np.random.default_rng(i).normal(0, 7 if g["estilo"] == "anime" else 3, (H // 2, W // 2)).astype(np.float32) for i in range(5)]
    grano = [cv2.resize(x, (W, H))[..., None].repeat(3, 2) for x in grano]
    gancho = de_pil(publicar.capa_texto(g["gancho"], W, H, 92, True))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sale = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", "scale=720:1280:flags=area", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                                 "-maxrate", "6M", "-bufsize", "12M", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(tmp / "mudo.mp4")], stdin=subprocess.PIPE)
        ultimo, n, muestras = None, 0, []
        for t, inicio, seg, dentro in linea:
            clip = carpeta / f"{t['id']}.mp4"
            if t["id"] == "placa":
                cuadros = cuadros_placa(g, ultimo, seg)
            elif clip.exists():
                cuadros = cuadros_video(clip, t.get("desde", 0), seg)
                cuadros = calcar(cuadros, estampas(g)[0]) if "{remera}" in t["imagen"] else map(llenar, cuadros)
            else:
                cuadros = cuadros_imagen(carpeta / f"{t['id']}.jpg", t, seg, g["estilo"], carpeta / f"{t['con']}.jpg" if t.get("con") else None)
            letras = [(s, [(q, de_cairo(sup), y) for q, sup, y in publicar.subtitulos(x, hz, frase, frase, s, False)], s + len(x) / hz + .15) for s, frase, x, hz in dentro if t["id"] != "placa"]
            for i, c in enumerate(cuadros):
                seg_t = i / FPS
                ultimo = c
                c = cv2.add(c, grano[int(n / FPS * 12) % 5], dtype=cv2.CV_8U)
                if t["id"] == g["golpe"] and seg_t < .07:
                    c = cv2.addWeighted(c, .35, np.full_like(c, 255), .65, 0)
                if t is tomas[0]:
                    pegar(c, gancho, alfa=1.)
                for s, capas, fin in letras:
                    if s <= seg_t < fin:
                        _, dibujo, y = [q for q in capas if q[0] <= max(seg_t, capas[0][0])][-1]
                        pegar(c, dibujo, 0, y + (170 if "{remera}" in t["imagen"] else 0))  # que no tape la estampa
                if i == int(seg * FPS * .55):
                    muestras.append(cv2.resize(c, (270, 480), interpolation=cv2.INTER_AREA))
                sale.stdin.write(c.tobytes())
                n += 1
            print("montada", t["id"], flush=True)
        sale.stdin.close()
        assert sale.wait() == 0, "falló ffmpeg"
        cv2.imwrite(str(RAIZ / f"guiones/{nombre}.jpg"), np.hstack(muestras), [cv2.IMWRITE_JPEG_QUALITY, 80])  # para revisar todo de un vistazo
        # sonido: música con el golpe en su toma, voces adelante y efectos
        marcas = [(a, "impacto") for t, a, _, _ in linea if t.get("efecto") == "impacto" or t["id"] == g["golpe"]]
        marcas += [(a + .1, "latido") for t, a, _, _ in linea if t.get("efecto") in ("ojos", "contra")] + [(a, "barrido") for t, a, _, _ in linea[1:] if t.get("mueve") or t["id"] == "placa"]
        mezclar(tmp, g["musica"], next(a for t, a, _, _ in linea if t["id"] == g["golpe"]), marcas, [(a + s, x, hz) for _, a, _, dentro in linea for s, _, x, hz in dentro], reloj, carpeta / "final.mp4")
    print(f"{nombre}: {reloj:.1f} s", flush=True)


def portada(g, carpeta):
    """Tapa tipo póster: la imagen más fuerte con el gancho en letras enormes. Es lo que se ve en la grilla del perfil."""
    from PIL import ImageDraw, ImageFont
    im = Image.fromarray(llenar(np.asarray(Image.open(carpeta / f"{g['golpe']}.jpg"))[..., ::-1])[..., ::-1])
    capa, texto = Image.new("L", (W, H)), re.sub(r"^POV:\s*", "", g["gancho"]).upper()
    dr, tam = ImageDraw.Draw(capa), 190
    while True:  # la letra más grande que entre en 3 renglones, dentro del cuadrado que muestra la grilla
        f, lineas = ImageFont.truetype(str(RAIZ / "fuentes/AlfaSlabOne-Regular.ttf"), tam), [""]
        for p in texto.split():
            junto = f"{lineas[-1]} {p}".strip()
            if f.getlength(junto) <= W - 130:
                lineas[-1] = junto
            else:
                lineas.append(p)
        if len(lineas) <= 3 and max(map(f.getlength, lineas)) <= W - 130 or tam < 60:
            break
        tam -= 6
    y = 1500 - len(lineas) * int(tam * 1.08)
    sombra = Image.new("L", (1, H))
    sombra.putdata([int(205 * suave((i - y + 330) / 420)) if i < 1500 else 205 for i in range(H)])
    im = Image.composite(Image.new("RGB", (W, H), "#120A18"), im, sombra.resize((W, H)))
    dr = ImageDraw.Draw(im)
    for i, l in enumerate(lineas):
        dr.text((W / 2, y + i * int(tam * 1.08)), l, font=f, fill="#FFD23F" if i % 2 == 0 else "white", anchor="ma", stroke_width=max(6, tam // 14), stroke_fill="#120A18")
    im.save(carpeta / "portada.jpg", quality=90)
    return carpeta / "portada.jpg"


def subir(nombre):
    import csv
    from datetime import datetime
    from zoneinfo import ZoneInfo

    import publicar
    registro = f"cine-{nombre}"
    if any(f["tiempo"] == registro for f in csv.DictReader(publicar.REGISTRO.open(encoding="utf-8"))):
        print(f"{nombre}: ya se publicó.")
        return
    g = leer(nombre)
    texto = f"{g['epigrafe']}\n\n🔗 {CIERRE}. {publicar.PROPIO}: escribinos por WhatsApp al +{publicar.WHATSAPP}\n\nHistoria de ficción. Imágenes, animación y voces hechas con herramientas de IA.\n\n{g['hashtags']} #TownEstiloUrbano"
    try:
        tapa = publicar.subir_fotos([portada(g, RAIZ / f"cine/{nombre}")])[0]
    except (Exception, SystemExit) as e:
        print(f"::warning::Sin portada: {e!r}"[:300])
        tapa = None
    media = publicar.publicar("reel", [RAIZ / f"cine/{nombre}/final.mp4"], texto, portada=tapa)
    with publicar.REGISTRO.open("a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.now(ZoneInfo("America/Argentina/Cordoba")).date(), registro, "reel", media])
    print(f"Publicado: {media}")


def sin_animar(g, carpeta):
    return [t["id"] for t in g["tomas"] if t.get("mueve") and not (carpeta / f"{t['id']}.mp4").exists()]


def publicados():
    import csv

    import publicar
    return {f["tiempo"]: f["fecha"] for f in csv.DictReader(publicar.REGISTRO.open(encoding="utf-8")) if f["tiempo"].startswith("cine-")}


def seguir(publicar_ya):
    """Una vuelta de la rutina diaria: avanza con el primer guion de la cola (guiones/cola.txt) y, si no hay ninguno, escribe uno. Sale como mucho un reel por día."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    hoy = str(datetime.now(ZoneInfo("America/Argentina/Cordoba")).date())
    lista = RAIZ / "guiones/cola.txt"
    cola = [n for n in lista.read_text(encoding="utf-8").split() if f"cine-{n}" not in publicados()]
    if not cola:
        cola = [f"r-{hoy}"]
        if not (RAIZ / f"guiones/{cola[0]}.json").exists():
            escribir(cola[0])
    lista.write_text("\n".join(cola) + "\n", encoding="utf-8")
    nombre = cola[0]
    g, carpeta = leer(nombre), RAIZ / f"cine/{nombre}"
    carpeta.mkdir(parents=True, exist_ok=True)
    imagenes(g, carpeta)
    videos(g, carpeta)
    faltan = sin_animar(g, carpeta)
    print(f"{nombre}: {'falta animar ' + ', '.join(faltan) if faltan else 'completo'}")
    if faltan or (publicar_ya and hoy in publicados().values()):
        return  # sigue en la próxima corrida
    armar(nombre)
    if publicar_ya:
        subir(nombre)
        shutil.rmtree(carpeta)  # ya está en Instagram: no hace falta guardar los clips


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("que", choices=("hacer", "armar", "subir", "seguir"))
    ap.add_argument("nombre", nargs="?", default="")
    ap.add_argument("--idea")
    ap.add_argument("--semilla", type=int, default=7)
    ap.add_argument("--publicar", action="store_true")
    a = ap.parse_args()
    if a.que == "seguir":
        return seguir(a.publicar)
    assert re.fullmatch(r"[a-z0-9-]+", a.nombre), "el nombre va en minúsculas, sin espacios"
    if a.que == "hacer":
        if not (RAIZ / f"guiones/{a.nombre}.json").exists():
            assert a.idea, "no existe ese guion: pasá --idea para escribirlo"
            escribir(a.nombre, a.idea)
        g, carpeta = leer(a.nombre), RAIZ / f"cine/{a.nombre}"
        carpeta.mkdir(parents=True, exist_ok=True)
        imagenes(g, carpeta, a.semilla)
        videos(g, carpeta)
        faltan = sin_animar(g, carpeta)
        if a.publicar and faltan:  # lo hecho queda guardado: al volver a correrlo solo pide lo que falta
            raise SystemExit(f"Faltan animar {', '.join(faltan)}: se terminó el cupo de video de hoy. No se publica; la próxima corrida pide solo lo que falta.")
    if a.que != "subir":
        armar(a.nombre)
    if a.que == "subir" or a.publicar:
        subir(a.nombre)


if __name__ == "__main__":
    main()
