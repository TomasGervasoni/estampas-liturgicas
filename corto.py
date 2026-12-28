"""Cortos de cualquier nicho con montaje rápido tipo anime/cine, 720p a 30 cuadros. Usa el motor gratis de cine.py (va al lado).
De cada clip de 5 s salen varios planos: la lista "cortes" del guion dice qué pedazo, con qué zoom y cuánto dura.

    python corto.py NOMBRE --guion guion.json --hasta imagenes   fichas y primer cuadro de cada toma (casi gratis)
    python corto.py NOMBRE --guion guion.json --hasta borrador   monta ya, con la imagen quieta donde falte el clip
    python corto.py NOMBRE --guion guion.json                    anima lo que falte y monta; rehacer el montaje no gasta cupo
"""
import argparse
import base64
import io
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
import requests
import soundfile
from PIL import Image

import cine
import publicar

FPS, HZ, CLIP_SEG = 30, 48000, 5
FORMATOS = {"vertical": ((1080, 1920), (448, 768)), "horizontal": ((1920, 1080), (768, 448))}  # se compone a 1080 y se guarda a 720
VOCES = {"hombre": "Nieto", "mujer": "Amiga", "señor": "Padre", "señora": "Abuela"}


def validar(g):
    ids, cortes = {t["id"]: t for t in g["tomas"]}, g["cortes"]
    assert g["formato"] in FORMATOS and g["estilo"] in cine.ESTILOS, "formato (vertical/horizontal) o estilo (anime/peli) que no existe"
    assert len(ids) == len(g["tomas"]) and not ids.keys() & g["elenco"].keys(), "ids repetidos"
    assert all(re.fullmatch(r"[a-z0-9-]+", i) for i in [*ids, *g["elenco"]]), "ids en minúsculas, números y guiones"
    assert 1 <= sum(bool(t.get("mueve")) for t in g["tomas"]) <= cine.VIDEOS_POR_DIA, f"entre 1 y {cine.VIDEOS_POR_DIA} tomas con mueve: el cupo diario no da para más"
    assert list((cine.RAIZ / "musica").glob(f"*/{g['musica']}*")), "música que no existe"
    assert 0 <= g["golpe"] < len(cortes), "golpe es el número de corte, desde 0"
    prenda = {"remera", "placa"} if g.get("estampa") else set()  # con "estampa" hay {remera} en las tomas y un corte "placa" de cierre
    if prenda:
        assert len(g["estampa"]) == 4 and g["estampa"][3] in range(4) and len(g["otras"]) == 2, "estampa mal armada"
    for t in g["tomas"]:
        usa = set(re.findall(r"{(\w+)}", t["imagen"]))
        assert usa <= g["elenco"].keys() | prenda - {"placa"} and len(usa) <= 4, f"{t['id']}: personaje fuera del elenco, o más de 4"
    for n, c in enumerate(cortes):
        assert c["toma"] in ids or (c["toma"] == "placa" and prenda and n == len(cortes) - 1), f"corte {n}: toma que no existe, o placa que no va al final"
        assert .25 <= c["seg"] <= CLIP_SEG and 1 <= c.get("zoom", 1) <= 2, f"corte {n}: seg de 0.25 a 5 y zoom de 1 a 2"
        assert c.get("desde", 0) + c["seg"] <= CLIP_SEG, f"corte {n}: se pasa del final del clip"
        assert c.get("efecto", "empuje") in cine.EFECTOS and c.get("efecto") != "contra", f"corte {n}: efecto que no existe"
        if c.get("dice"):
            quien = c["dice"][0]
            assert len(c["dice"]) == 3 and (quien == "N" or g["elenco"].get(quien, [""])[0] in VOCES), f"corte {n}: dice es [quién, matiz, frase] y ese personaje necesita tipo de voz"


def pedir_imagen(texto, refs, semilla):
    """Como la de cine.py, pero respeta el formato."""
    vertical = cine.W < cine.H
    datos = {"prompt": (None, texto), "width": (None, "768" if vertical else "1344"), "height": (None, "1344" if vertical else "768"), "seed": (None, str(semilla))}
    for i, im in enumerate(refs):
        im = im.convert("RGB")
        im.thumbnail((511, 511))
        b = io.BytesIO()
        im.save(b, "PNG")
        datos[f"input_image_{i}"] = (f"{i}.png", b.getvalue(), "image/png")
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/{cine.FLUX}",
                      headers={"Authorization": f"Bearer {os.environ['CF_API_TOKEN']}"}, files=datos, timeout=180)
    if not r.ok:
        raise SystemExit(f"Cloudflare {r.status_code}: {r.text[:300]}")
    return Image.open(io.BytesIO(base64.b64decode(r.json()["result"]["image"]))).convert("RGB")


def preparar(g):
    """Pone el motor de cine.py en el formato, el estilo y la velocidad de este guion."""
    (cine.W, cine.H), cine.CLIP = FORMATOS[g["formato"]]
    cine.FPS, cine.pedir_imagen = FPS, pedir_imagen
    if not g.get("estampa"):
        cine.NITIDO = ""
    encuadre = "vertical composition" if g["formato"] == "vertical" else "wide horizontal cinematic composition"
    cine.ESTILOS[g["estilo"]] = (f"{g['look']} {encuadre}. No text, no captions, no logos. ", f"{g['look']} Only natural sound effects, no music, no speech. ")


# ---------- Hojas para revisar de un vistazo ----------
def hoja(filas, destino):
    alto = max(len(f) for f in filas)
    an, al = (150, 266) if cine.W < cine.H else (240, 135)
    lienzo = np.zeros(((al + 22) * len(filas), an * alto, 3), np.uint8)
    for y, fila in enumerate(filas):
        for x, (texto, im) in enumerate(fila):
            Y, X = y * (al + 22), x * an
            lienzo[Y:Y + al, X:X + an] = cv2.resize(im, (an, al), interpolation=cv2.INTER_AREA)
            cv2.putText(lienzo, texto, (X + 4, Y + al + 16), cv2.FONT_HERSHEY_SIMPLEX, .42, (0, 255, 255), 1, cv2.LINE_AA)
    cv2.imwrite(str(destino), lienzo, [cv2.IMWRITE_JPEG_QUALITY, 85])


def hoja_tomas(g, carpeta):
    filas = [[(n, cv2.imread(str(carpeta / f"{n}.jpg"))) for n in g["elenco"]]] if g["elenco"] else []
    for t in g["tomas"]:
        fila = [(t["id"][:18], cv2.imread(str(carpeta / f"{t['id']}.jpg")))]
        if (carpeta / f"{t['id']}.mp4").exists():
            c = cine.leer_clip(carpeta / f"{t['id']}.mp4")
            fila += [(f"{s:.1f}s", c[int(s * 24)]) for s in np.arange(0, CLIP_SEG, .5) if int(s * 24) < len(c)]
        filas.append(fila)
    hoja(filas, carpeta / "hoja-tomas.jpg")


# ---------- Montaje ----------
def encuadrar(c, zoom, foco):
    if zoom == 1:
        return c
    x, y = (float(np.clip(f * n, n / 2 / zoom, n - n / 2 / zoom)) for f, n in zip(foco, (cine.W, cine.H)))
    m = np.float32([[zoom, 0, cine.W / 2 - x * zoom], [0, zoom, cine.H / 2 - y * zoom]])
    return cv2.warpAffine(c, m, (cine.W, cine.H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def latigo(c, fuerza):
    """Paneo borroso que une dos planos."""
    return cv2.blur(np.roll(c, int(cine.W * .3 * fuerza), 1), (int(cine.W * .22 * fuerza) | 1, 1))


def sonido_clip(archivo, desde, seg):
    """El sonido que LTX generó para ese pedazo, a la misma velocidad que la imagen."""
    c = cine.leer_clip(archivo)
    inicio = cine.arranque(cine.poses(c)[1], round(desde * 24))
    ritmo = min(1.25, (len(c) - 1 - inicio) / 24 / seg)  # la misma cuenta que cine.cuadros_video
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{inicio / 24:.3f}", "-t", f"{seg * ritmo:.3f}", "-i", archivo, "-vn", "-af", f"atempo={max(.5, ritmo):.4f}", "-f", "f32le", "-ac", "1", "-ar", str(HZ), "-"], capture_output=True)
    x = np.frombuffer(r.stdout, np.float32)[:int(seg * HZ)].copy()  # vacío si el clip vino mudo
    if len(x) > 1000:
        borde = np.linspace(0, 1, 480, dtype=np.float32)
        x[:480] *= borde
        x[-480:] *= borde[::-1]
    return x


def grabar_voces(g):
    """{número de corte: (frase, muestras, hz)}"""
    con_voz = [(n, *c["dice"]) for n, c in enumerate(g["cortes"]) if c.get("dice")]
    if not con_voz:
        return {}
    def voz(q): return publicar.NARRADORA[0] if q == "N" else publicar.PERSONAJES[VOCES[g["elenco"][q][0]]][0]
    audio = publicar.locutar([((voz(q), matiz), frase) for _, q, matiz, frase in con_voz])
    return {n: (frase, np.asarray(x, np.float32), hz) for (n, _, _, frase), (_, x, hz) in zip(con_voz, audio)}


def dialogo(g, carpeta, tomas=2):
    """La charla entera en un solo pedido a Gemini: dos actores fijos que se contestan. g["gemini"]: {"personaje": "Voz"}, justo dos."""
    turnos = [c["dice"] for c in g["cortes"] if c.get("dice")]
    voces = [{"speaker": q, "voice": v} for q, v in g["gemini"].items()]
    listas = 0
    for modelo in ("gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview", "gemini-2.5-pro-preview-tts", "gemini-3.8-flash-lite-tts"):
        if "3.8" in modelo:
            contenido = [{"type": "text", "text": f, "annotations": [{"type": "speech_metadata", "speaker": q, "style": f"{publicar.TONO_VOZ}, {m}"}]} for q, m, f in turnos]
            cuerpo = {"input": [{"type": "user_input", "content": contenido}], "generation_config": {"speech_config": {"mode": "conversational", "speakers": voces}}}
        else:
            cuerpo = {"input": g["direccion"] + "\n\n" + "\n".join(f"{q}: {f}" for q, _, f in turnos), "generation_config": {"speech_config": voces}}
        while listas < tomas:
            r = requests.post("https://generativelanguage.googleapis.com/v1beta/interactions", headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]}, json={"model": modelo, "response_format": {"type": "audio"}, **cuerpo}, timeout=300)
            datos = [b for paso in r.json().get("steps", []) for b in paso.get("content", []) if b.get("data")] if r.ok else []
            if not datos:
                print(f"::warning::{modelo} {r.status_code}: {r.text[:260]}")
                break
            crudo = base64.b64decode(datos[0]["data"])
            destino = carpeta / f"voz-dialogo-{listas}.wav"
            if crudo[:4] == b"RIFF":
                destino.write_bytes(crudo)
            else:  # PCM pelado
                soundfile.write(destino, np.frombuffer(crudo, "<i2"), int((re.search(r"rate=(\d+)", datos[0].get("mime_type", "")) or [0, 24000])[1]))
            listas += 1
            print("Voces de", modelo, flush=True)
    if not listas:
        raise SystemExit("Error: ningún modelo de Gemini tiene cupo ahora")


def montar(g, carpeta):
    W, H, cortes, tomas = cine.W, cine.H, g["cortes"], {t["id"]: t for t in g["tomas"]}
    largos = [round(c["seg"] * FPS) / FPS for c in cortes]
    inicios = [round(sum(largos[:n]) * FPS) / FPS for n in range(len(cortes))]
    frases, libre = [], .1  # una voz puede seguir sobre los planos siguientes, pero nunca pisar a otra
    for n, (frase, x, hz) in sorted(grabar_voces(g).items()):
        s = max(inicios[n] + .08, libre)
        libre = s + len(x) / hz + .12
        capas = [(q, cine.de_cairo(sup), y) for q, sup, y in publicar.subtitulos(x, hz, frase, frase, s, False)]
        frases.append((s, s + len(x) / hz + .1, capas, x, hz))
    if libre + .3 > sum(largos):  # el último plano espera a que terminen de hablar
        largos[-1] = min(round((libre + .3 - inicios[-1]) * FPS) / FPS, CLIP_SEG)
        if libre > inicios[-1] + largos[-1]:
            print("::warning::La última frase no entra: acortala o adelantala.")
    total = inicios[-1] + largos[-1]
    grano = [cv2.resize(np.random.default_rng(i).normal(0, 6 if g["estilo"] == "anime" else 3, (H // 2, W // 2)).astype(np.float32), (W, H))[..., None].repeat(3, 2) for i in range(5)]
    gancho = cine.de_pil(publicar.capa_texto(g["gancho"], W, H, 92, True)) if g.get("gancho") else None
    marcas, ambiente, muestras, cuadro, ultimo = [(inicios[g["golpe"]], "impacto")], np.zeros(int((total + 1) * HZ), np.float32), [], 0, None
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sale = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-vf", f"scale={W * 2 // 3}:{H * 2 // 3}:flags=area", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                                 "-maxrate", "8M", "-bufsize", "16M", "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(tmp / "mudo.mp4")], stdin=subprocess.PIPE)
        for n, (c, inicio, seg) in enumerate(zip(cortes, inicios, largos)):
            clip, zoom, foco = carpeta / f"{c['toma']}.mp4", c.get("zoom", 1), c.get("foco", (.5, .42))
            if c["toma"] == "placa":
                cuadros = cine.cuadros_placa(g, ultimo, seg)
            elif clip.exists():
                cuadros = cine.cuadros_video(clip, c.get("desde", 0), seg)
                cuadros = cine.calcar(cuadros, cine.estampas(g)[0]) if "{remera}" in tomas[c["toma"]]["imagen"] else map(cine.llenar, cuadros)
                x, i = sonido_clip(clip, c.get("desde", 0), seg), int(inicio * HZ)
                ambiente[i:i + len(x)] += x[:len(ambiente) - i]
            else:
                cuadros = cine.cuadros_imagen(carpeta / f"{c['toma']}.jpg", {"efecto": c.get("efecto", "empuje" if tomas[c["toma"]].get("mueve") else "impacto"), "foco": foco}, seg, g["estilo"])
            baja = 170 if "{remera}" in tomas.get(c["toma"], {}).get("imagen", "") else 0  # que el subtítulo no tape la estampa
            if c.get("latigo"):
                marcas.append((inicio, "barrido"))
            sigue_latigo, total_c = n + 1 < len(cortes) and cortes[n + 1].get("latigo"), round(seg * FPS)
            for i, im in enumerate(cuadros):
                t, ultimo = cuadro / FPS, im
                im = encuadrar(im, zoom, foco)
                if c.get("latigo") and i < 3:
                    im = latigo(im, (3 - i) / 3)
                elif sigue_latigo and i >= total_c - 3:
                    im = latigo(im, (i - total_c + 4) / 3)
                im = cv2.add(im, grano[int(t * 12) % 5], dtype=cv2.CV_8U)
                if n == g["golpe"] and i < 2:
                    im = cv2.addWeighted(im, .35, np.full_like(im, 255), .65, 0)
                if gancho is not None and t < 1.8:
                    cine.pegar(im, gancho)
                for s, fin, capas, _, _ in frases:
                    if s <= t < fin and c["toma"] != "placa":  # el cierre ya trae sus textos
                        _, dibujo, y = [q for q in capas if q[0] <= max(t, capas[0][0])][-1]
                        cine.pegar(im, dibujo, (W - dibujo.shape[1]) // 2, y + baja if W < H else H - dibujo.shape[0] - 50)
                if i == total_c // 2:
                    muestras.append((f"{n} {inicio:.1f}s", cv2.resize(im, (W // 4, H // 4), interpolation=cv2.INTER_AREA)))
                sale.stdin.write(im.tobytes())
                cuadro += 1
            print("montado", n, c["toma"], flush=True)
        sale.stdin.close()
        assert sale.wait() == 0, "falló ffmpeg"
        hoja([muestras[i:i + 8] for i in range(0, len(muestras), 8)], carpeta / "hoja-final.jpg")
        voz = np.zeros_like(ambiente)
        for s, _, _, x, hz in frases:
            y = np.interp(np.arange(0, len(x), hz / HZ), np.arange(len(x)), x)
            y *= .16 / max(1e-6, np.sqrt(np.mean(y[np.abs(y) > .02] ** 2)))
            i = int(s * HZ)
            voz[i:i + len(y)] += y[:len(voz) - i]
        fx = cine.efectos_sonoros(marcas, total)[:len(ambiente)] * .4
        fx = np.pad(fx, (0, len(ambiente) - len(fx))) + ambiente * g.get("ambiente", .6)
        soundfile.write(tmp / "voz.wav", np.tanh(voz)[:, None].repeat(2, 1), HZ)
        soundfile.write(tmp / "fx.wav", np.tanh(fx)[:, None].repeat(2, 1), HZ)
        musica = next((cine.RAIZ / "musica").glob(f"*/{g['musica']}*"))
        explota = re.search(r"_([\d.]+)$", musica.stem)  # el segundo donde explota va en el nombre del archivo
        corre = float(explota[1]) - inicios[g["golpe"]] if explota else 0
        entrada = f"atrim=start={corre:.3f},asetpts=PTS-STARTPTS" if corre >= 0 else f"adelay={int(-corre * 1000)}:all=1"
        filtros = (f"[1:a]{entrada},apad,volume=.55,afade=t=in:d=0.1,afade=t=out:st={total - .8:.2f}:d=0.8[m];[2:a]asplit[v][k];[m][k]sidechaincompress=threshold=.03:ratio=5:attack=8:release=260[mm];"
                   "[mm][v][3:a]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,aformat=channel_layouts=stereo[a]")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp / "mudo.mp4", "-i", musica, "-i", tmp / "voz.wav", "-i", tmp / "fx.wav", "-filter_complex", filtros, "-map", "0:v", "-map", "[a]", "-t", f"{total:.3f}",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", carpeta / "final.mp4"], check=True)
    print(f"listo: {total:.1f} s, {len(cortes)} cortes", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("nombre")
    ap.add_argument("--guion", required=True)
    ap.add_argument("--hasta", choices=("voces", "imagenes", "borrador", "todo"), default="todo")
    a = ap.parse_args()
    assert re.fullmatch(r"[a-z0-9-]+", a.nombre), "el nombre va en minúsculas, sin espacios"
    g = json.loads(Path(a.guion).read_text(encoding="utf-8"))
    validar(g)
    preparar(g)
    carpeta = cine.RAIZ / f"cine/{a.nombre}"
    carpeta.mkdir(parents=True, exist_ok=True)
    publicar.VOCES = carpeta / "voces"
    for viejo in ("final.mp4", "hoja-final.jpg"):  # que nunca se entregue un montaje viejo
        (carpeta / viejo).unlink(missing_ok=True)
    if a.hasta == "voces":  # solo el audio de cada frase, para animar por fuera
        for viejo in carpeta.glob("voz-*.wav"):
            viejo.unlink()
        if g.get("gemini"):
            return dialogo(g, carpeta)
        if g.get("edge"):  # voces neuronales de Microsoft: {"personaje": "es-AR-ElenaNeural"}; cada corte puede llevar "tono" y "ritmo"
            for n, c in enumerate(g["cortes"]):
                quien, _, frase = c["dice"]
                subprocess.run(["edge-tts", "--voice", g["edge"][quien], f"--rate={c.get('ritmo', '+0%')}", f"--pitch={c.get('tono', '+0Hz')}", "--text", frase, "--write-media", "/tmp/v.mp3"], check=True, timeout=60)
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", "/tmp/v.mp3", carpeta / f"voz-{n:02}.wav"], check=True)
            return
        for n, (_, x, hz) in grabar_voces(g).items():
            soundfile.write(carpeta / f"voz-{n:02}.wav", x, hz)
        return
    cine.imagenes(g, carpeta)
    if a.hasta == "todo":
        cine.videos(g, carpeta)
    hoja_tomas(g, carpeta)
    faltan = cine.sin_animar(g, carpeta)
    if a.hasta == "imagenes":
        print("imágenes listas")
    elif faltan and a.hasta == "todo":
        print("falta animar:", ", ".join(faltan))
    else:
        montar(g, carpeta)


if __name__ == "__main__":
    main()
