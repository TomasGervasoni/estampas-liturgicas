"""Cortos con look de película a partir de un guion corto (guiones/<nombre>.json), todo con servicios gratis:
imágenes con FLUX.2 klein (Cloudflare), movimiento con LTX 2.5 (Hugging Face), voces de publicar.py y montaje propio.
Cada pieza se pide una sola vez y queda en cine/<nombre>/, así rehacer el montaje no gasta cupo.

    python cine.py hacer NOMBRE [--publicar]          todo de punta a punta
    python cine.py hacer NOMBRE --idea "una idea"     además escribe el guion (Gemini, gratis)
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
W, H, FPS = 1080, 1920, 24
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
VIDEOS_POR_DIA = 5  # lo que da una cuenta gratis de Hugging Face con clips de 3 segundos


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
    assert sum(bool(t.get("mueve")) for t in g["tomas"]) <= VIDEOS_POR_DIA, f"más de {VIDEOS_POR_DIA} tomas con movimiento: no alcanza el cupo de un día"
    for t in g["tomas"]:
        nombres = set(re.findall(r"{(\w+)}", t["imagen"]))
        assert nombres <= {*g["elenco"], "remera"}, f"{t['id']}: personaje que no está en el elenco"
        assert len(nombres) <= 4, f"{t['id']}: como mucho 4 referencias por imagen"
        assert t.get("efecto", "empuje") in EFECTOS, f"{t['id']}: efecto que no existe"
        assert all(q == "N" or q in g["elenco"] for q, _, _ in dichos(t)), f"{t['id']}: habla alguien que no está en el elenco"
        assert all(q == "N" or g["elenco"][q][0] in ("hombre", "mujer", "señor", "señora") for q, _, _ in dichos(t)), f"{t['id']}: falta el tipo de voz"


def escribir(nombre, idea):
    """Guion nuevo a partir de una idea, siguiendo el formato de los que ya funcionaron."""
    ejemplo = (RAIZ / "guiones/abuela.json").read_text(encoding="utf-8")
    pedido = f"""Sos guionista de cortos cómicos y cinematográficos de 20 a 25 segundos para Town Estilo Urbano, marca de remeras personalizadas de Córdoba, Argentina.
Escribí un guion NUEVO con esta idea: {idea}
Devolvé solo un JSON con la misma forma que este ejemplo:
{ejemplo}
Reglas:
- 6 a 8 tomas. Gancho fuerte en la primera, problema que crece, remate gracioso, y al final los personajes con la remera puesta: esa toma usa {{remera}} y lleva "mueve".
- Entre 3 y {VIDEOS_POR_DIA} tomas con "mueve" (las de más acción). Las demás llevan "efecto": empuje, aleja, temblor, ojos, impacto o lampara, y "foco" [x, y] entre 0 y 1 donde está lo importante.
- "imagen" y "mueve" en inglés, muy visuales, una sola acción clara desde el primer cuadro, sin textos escritos en la imagen. Nombrá a los personajes solo con llaves; como mucho 4 llaves por toma.
- "dice" en español rioplatense, frases de 2 a 7 palabras; hablan N (narradora) y hasta dos personajes más. Elenco: "hombre", "mujer", "señor" o "señora" (mayores), o "" si no habla.
- "estilo": peli o anime. "musica": persecucion (divertida) o duelo (tensa). "golpe": id de la toma donde explota la música, entre la 2 y la 5.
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
        pedir_imagen(estilo + texto, fuentes, semilla).save(destino, quality=93)
        print("imagen", nombre, flush=True)


def videos(g, carpeta):
    faltan = [t for t in g["tomas"] if t.get("mueve") and not (carpeta / f"{t['id']}.mp4").exists()]
    if not faltan:
        return
    from gradio_client import Client, handle_file
    try:
        cliente = Client("Upsampler/ltx-2-5", token=os.environ.get("HF_TOKEN") or None)
        for t in sorted(faltan, key=lambda t: "{remera}" not in t["imagen"]):  # si el cupo no alcanza, que al menos salga la de la remera
            v = cliente.predict(prompt=ESTILOS[g["estilo"]][1] + t["mueve"] + NITIDO, image_path=handle_file(str(carpeta / f"{t['id']}.jpg")), height=1344, width=768,
                                duration_s=3, seed=7, decoder="conv", auto_len=False, randomize_seed=False, do_enhance=False, api_name="/generate_video")
            shutil.copy(v["video"] if isinstance(v, dict) else v, carpeta / f"{t['id']}.mp4")
            print("video", t["id"], flush=True)
    except Exception as e:  # sin cupo o con la demo caída, esas tomas salen con la imagen y movimiento de cámara
        print(f"::warning::Quedan tomas sin video: {str(e)[:300]}")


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
        ritmo = min(1.25, 14 * len(x) / hz / len(frase))
        if ritmo > 1.03:
            crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", archivo, "-af", f"atempo={ritmo:.3f}", "-f", "f32le", "-ac", "1", "-ar", str(hz), "-"], capture_output=True, check=True).stdout
            x = np.frombuffer(crudo, np.float32)
        salida.append((donde, frase, np.asarray(x, np.float32), hz))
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
    """Los cuadros de un clip llevados a `seg` segundos; si hay que estirarlo, se inventan cuadros intermedios para que no salte."""
    dura = float(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=duration", "-of", "csv=p=0", archivo], capture_output=True, text=True, check=True).stdout)
    k = max(1, seg / (dura - desde - .05))
    filtro = f"setpts={k:.4f}*(PTS-STARTPTS)" + (f",minterpolate=fps={FPS}:mi_mode=mci" if k > 1.03 else f",fps={FPS}")
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(desde), "-i", archivo, "-an", "-vf", filtro + ",scale=768:1344", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], capture_output=True, check=True).stdout
    todos = np.frombuffer(crudo, np.uint8).reshape(-1, 1344, 768, 3)
    n = round(seg * FPS)
    return [llenar(todos[min(i, len(todos) - 1)]) for i in range(n)]


def calcar(cuadros, diseno):
    """La IA deforma las letras al mover la remera: se borra esa estampa y se pone la real, siguiendo el movimiento y la luz de la tela."""
    import cv2
    d = de_pil(diseno.crop(diseno.getbbox()))
    d = cv2.resize(d, (360, 360 * d.shape[0] // d.shape[1]), interpolation=cv2.INTER_AREA)
    a = d[..., 3:].astype(np.float32) / 255
    plano = cv2.cvtColor((d[..., :3] * a + 255 * (1 - a)).astype(np.uint8), cv2.COLOR_BGR2GRAY)
    grises = [cv2.cvtColor(c, cv2.COLOR_BGR2GRAY) for c in cuadros]
    sift = cv2.SIFT_create(4000)
    (kd, dd), (kf, df) = sift.detectAndCompute(plano, None), sift.detectAndCompute(grises[0], None)
    buenos = [p for p, q in cv2.BFMatcher().knnMatch(dd, df, k=2) if p.distance < .78 * q.distance]
    if len(buenos) < 8:
        print("::warning::No encontré la estampa en la toma; queda la de la IA.")
        return cuadros
    m, ok = cv2.estimateAffinePartial2D(np.float32([kd[p.queryIdx].pt for p in buenos]), np.float32([kf[p.trainIdx].pt for p in buenos]), ransacReprojThreshold=6)
    if m is None or ok.sum() < 7:
        print("::warning::No encontré la estampa en la toma; queda la de la IA.")
        return cuadros
    # sigue los puntos de la estampa cuadro a cuadro
    m, camino = np.vstack([m, [0, 0, 1]]), []
    for k, gris in enumerate(grises):
        if k:
            zona = cv2.warpAffine((d[..., 3] > 0).astype(np.uint8), m[:2], (W, H), flags=cv2.INTER_NEAREST)
            p = cv2.goodFeaturesToTrack(grises[k - 1], 300, .01, 6, mask=zona)
            if p is not None:
                q, va, _ = cv2.calcOpticalFlowPyrLK(grises[k - 1], gris, p, None, winSize=(31, 31), maxLevel=4)
                r, vuelve, _ = cv2.calcOpticalFlowPyrLK(gris, grises[k - 1], q, None, winSize=(31, 31), maxLevel=4)
                bien = (va & vuelve).ravel().astype(bool) & (np.linalg.norm((p - r).reshape(-1, 2), axis=1) < 1.5)
                paso = cv2.estimateAffinePartial2D(p[bien], q[bien], ransacReprojThreshold=2)[0] if bien.sum() >= 8 else None
                if paso is not None:
                    m = np.vstack([paso, [0, 0, 1]]) @ m
        camino.append(m[:2].copy())
    camino = np.array(camino)
    peso = np.array([1, 3, 5, 3, 1]) / 13
    bordes = np.pad(camino, ((2, 2), (0, 0), (0, 0)), "edge")
    camino = sum(p * bordes[i:i + len(camino)] for i, p in enumerate(peso)).astype(np.float32)
    borrar = cv2.dilate(d[..., 3], cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (47, 41)))
    for c, m in zip(cuadros, camino):
        zona = cv2.warpAffine(borrar, m, (W, H), flags=cv2.INTER_LINEAR)
        chica = cv2.resize(c, (W // 4, H // 4), interpolation=cv2.INTER_AREA).astype(np.float32)
        libre = 1 - cv2.dilate(cv2.resize(zona, (W // 4, H // 4)), np.ones((3, 3))).astype(np.float32)[..., None] / 255
        tela = cv2.GaussianBlur(chica * libre, (0, 0), 14) / np.maximum(cv2.GaussianBlur(libre, (0, 0), 14)[..., None], 1e-4)
        tela = cv2.resize(tela, (W, H), interpolation=cv2.INTER_LINEAR)
        z = cv2.GaussianBlur(zona, (0, 0), 3).astype(np.float32)[..., None] / 255
        s = cv2.warpAffine(d, m, (W, H), flags=cv2.INTER_AREA).astype(np.float32)
        q = s[..., 3:] / 255
        limpio = c * (1 - z) + tela * z
        luz = np.clip(tela / 245, 0, 1.05)
        c[:] = np.clip(limpio * (1 - q) + s[..., :3] * luz * q, 0, 255).astype(np.uint8)
    return cuadros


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
        dx, dy = azar.normal(0, golpe / 2 + 1e-9, 2)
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
            m = lineas[i // 2 % 3][..., None].astype(np.float32) / 255 * .8
            c = (c * (1 - m) + (255 if efecto == "impacto" else 20) * m).astype(np.uint8)
        if efecto == "impacto" and i < 3:
            c = 255 - c if i == 1 else np.full_like(c, 250)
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


def armar(nombre):
    import cv2
    import soundfile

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
        minimo = t.get("seg", 2.9 if t.get("mueve") else 2.2) if t["id"] != "placa" else 4.2
        seg = round(max(minimo, s + (.6 if t["id"] == "placa" else 0) if dentro else minimo) * FPS) / FPS
        linea.append((t, reloj, seg, dentro))
        reloj += seg
    grano = [np.random.default_rng(i).normal(0, 7 if g["estilo"] == "anime" else 3, (H // 2, W // 2)).astype(np.float32) for i in range(5)]
    grano = [cv2.resize(x, (W, H))[..., None].repeat(3, 2) for x in grano]
    gancho = de_pil(publicar.capa_texto(g["gancho"], W, H, 92, True))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sale = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                                 "-maxrate", "7M", "-bufsize", "14M", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(tmp / "mudo.mp4")], stdin=subprocess.PIPE)
        ultimo, n, muestras = None, 0, []
        for t, inicio, seg, dentro in linea:
            clip = carpeta / f"{t['id']}.mp4"
            if t["id"] == "placa":
                cuadros = cuadros_placa(g, ultimo, seg)
            elif clip.exists():
                cuadros = cuadros_video(clip, t.get("desde", 0), seg)
                if "{remera}" in t["imagen"]:
                    cuadros = calcar(cuadros, estampas(g)[0])
            else:
                cuadros = cuadros_imagen(carpeta / f"{t['id']}.jpg", t, seg, g["estilo"], carpeta / f"{t['con']}.jpg" if t.get("con") else None)
            letras = [(s, [(q, de_cairo(sup), y) for q, sup, y in publicar.subtitulos(x, hz, frase, frase, s, False)], s + len(x) / hz + .15) for s, frase, x, hz in dentro if t["id"] != "placa"]
            for i, c in enumerate(cuadros):
                seg_t = i / FPS
                ultimo = c
                c = cv2.add(c, grano[n // 2 % 5], dtype=cv2.CV_8U)
                if t["id"] == g["golpe"] and i < 2:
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
        soundfile.write(tmp / "fx.wav", np.clip(efectos_sonoros(marcas, reloj) * .5, -1, 1)[:, None].repeat(2, 1), 48000)
        pista = np.zeros(int((reloj + 1) * 48000), np.float32)
        for _, a, _, dentro in linea:
            for s, _, x, hz in dentro:
                y = np.interp(np.arange(0, len(x), hz / 48000), np.arange(len(x)), x)
                y *= .16 / max(1e-6, np.sqrt(np.mean(y[np.abs(y) > .02] ** 2)))  # todas las voces al mismo volumen
                i = int((a + s) * 48000)
                pista[i:i + len(y)] += y[:len(pista) - i]
        soundfile.write(tmp / "voz.wav", np.tanh(pista)[:, None].repeat(2, 1), 48000)
        musica = next((RAIZ / "musica/cine").glob(f"{g['musica']}_*"))
        corre = float(musica.stem.split("_")[1]) - next(a for t, a, _, _ in linea if t["id"] == g["golpe"])
        entrada = f"atrim=start={corre:.3f},asetpts=PTS-STARTPTS" if corre >= 0 else f"adelay={int(-corre * 1000)}:all=1"
        filtros = (f"[1:a]{entrada},apad,volume=.55,afade=t=in:d=0.15,afade=t=out:st={reloj - 1.2:.2f}:d=1.2[m];[2:a]asplit[v][k];[m][k]sidechaincompress=threshold=.03:ratio=5:attack=8:release=260[mm];"
                   "[mm][v][3:a]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,aformat=channel_layouts=stereo[a]")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp / "mudo.mp4", "-i", musica, "-i", tmp / "voz.wav", "-i", tmp / "fx.wav", "-filter_complex", filtros, "-map", "0:v", "-map", "[a]", "-t", f"{reloj:.3f}",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", carpeta / "final.mp4"], check=True)
    print(f"{nombre}: {reloj:.1f} s", flush=True)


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
    media = publicar.publicar("reel", [RAIZ / f"cine/{nombre}/final.mp4"], texto)
    with publicar.REGISTRO.open("a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.now(ZoneInfo("America/Argentina/Cordoba")).date(), registro, "reel", media])
    print(f"Publicado: {media}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("que", choices=("hacer", "armar", "subir"))
    ap.add_argument("nombre")
    ap.add_argument("--idea")
    ap.add_argument("--semilla", type=int, default=7)
    ap.add_argument("--publicar", action="store_true")
    a = ap.parse_args()
    assert re.fullmatch(r"[a-z0-9-]+", a.nombre), "el nombre va en minúsculas, sin espacios"
    if a.que == "hacer":
        if not (RAIZ / f"guiones/{a.nombre}.json").exists():
            assert a.idea, "no existe ese guion: pasá --idea para escribirlo"
            escribir(a.nombre, a.idea)
        g, carpeta = leer(a.nombre), RAIZ / f"cine/{a.nombre}"
        carpeta.mkdir(parents=True, exist_ok=True)
        imagenes(g, carpeta, a.semilla)
        videos(g, carpeta)
        faltan = [t["id"] for t in g["tomas"] if t.get("mueve") and not (carpeta / f"{t['id']}.mp4").exists()]
        if a.publicar and len(faltan) > 1:  # lo hecho queda guardado: al volver a correrlo solo pide lo que falta
            raise SystemExit(f"Faltan animar {', '.join(faltan)}: se terminó el cupo de video de hoy. No se publica; volvé a correrlo mañana.")
    if a.que != "subir":
        armar(a.nombre)
    if a.que == "subir" or a.publicar:
        subir(a.nombre)


if __name__ == "__main__":
    main()
