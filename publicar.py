"""Genera y publica en Instagram el contenido del día según el año litúrgico.

  python publicar.py                      genera lo de hoy (publica solo si PUBLICAR=true)
  python publicar.py --fecha 2027-02-16   vista previa de otra fecha, nunca publica
  python publicar.py --calendario         muestra el plan del año litúrgico
"""
import argparse, base64, csv, io, os, subprocess, tempfile, time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps

from contenido import CIERRE, DIAS, ESTILO, FESTIVIDADES, HISTORIAS, MARCA, PERSONAJES, WHATSAPP

RAIZ = Path(__file__).parent
SALIDA = RAIZ / "salida"
REGISTRO = RAIZ / "publicados.csv"
ANTICIPO = 25  # días de preventa antes de cada tiempo
MODELO = "@cf/black-forest-labs/flux-2-klein-9b"
HF_SPACE = "zerogpu-aoti/wan2-2-fp8da-aoti-faster"
VOZ = Path(os.environ.get("VOZ", RAIZ / "voz"))
GRAPH = "https://graph.facebook.com/v25.0"
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
NOMBRES = {"adviento": "el Adviento", "navidad": "la Navidad", "bautismo": "el Bautismo del Señor",
           "cuaresma": "la Cuaresma", "pascua": "la Pascua", "pentecostes": "Pentecostés"}
HASHTAGS = {"adviento": "#Adviento", "navidad": "#Navidad", "bautismo": "#BautismoDelSeñor #JuanElBautista",
            "cuaresma": "#Cuaresma #SemanaSanta", "pascua": "#Pascua #Resucitó", "pentecostes": "#Pentecostés #EspírituSanto"}
# Evangelio de apertura de cada tiempo, por ciclo A, B, C
EVANGELIO = {
    "adviento": ("Mt 24, 37-44", "Mc 13, 33-37", "Lc 21, 25-28.34-36"),
    "navidad": ("Jn 1, 1-18",) * 3,
    "bautismo": ("Mt 3, 13-17", "Mc 1, 7-11", "Lc 3, 15-16.21-22"),
    "cuaresma": ("Mt 4, 1-11", "Mc 1, 12-15", "Lc 4, 1-13"),
    "pascua": ("Jn 20, 1-9",) * 3,
    "pentecostes": ("Jn 20, 19-23",) * 3,
}
for t, f in FESTIVIDADES.items():
    NOMBRES[t], HASHTAGS[t] = f["nombre"], f["hashtags"]
    if "evangelio" in f:
        EVANGELIO[t] = f["evangelio"]


# ---------- Calendario ----------
def pascua(y):
    a, b, c = y % 19, y // 100, y % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes, dia = divmod(h + l - 7 * m + 114, 31)
    return date(y, mes, dia + 1)


def campanias(y):
    """Año litúrgico que termina en `y`: {tiempo: (preventa, inicio, fin)}."""
    dias = timedelta
    nav = date(y - 1, 12, 25)
    adv = nav - dias(nav.weekday() + 1 + 21)
    reyes = date(y, 1, 6)  # en Argentina la Epifanía es fija; el Bautismo, el domingo siguiente
    bau = reyes + dias((6 - reyes.weekday()) or 7)
    pas = pascua(y)
    antes = dias(ANTICIPO)

    def dia(fecha):
        if isinstance(fecha, int):
            return pas + dias(fecha)
        mes, resto = map(int, fecha.split("-")) if isinstance(fecha, str) else (fecha[1], None)
        anio = y - (mes >= 11)
        if resto:
            return date(anio, mes, resto)
        primero = date(anio, mes, 1)
        return primero + dias((fecha[0] - primero.weekday()) % 7 + 7 * (fecha[2] - 1))

    fiestas = {t: (dia(f["fecha"]) - dias(f.get("antes", ANTICIPO)), dia(f["fecha"]), dia(f["fecha"])) for t, f in FESTIVIDADES.items()}
    return fiestas | {
        "adviento": (adv - antes, adv, nav - dias(1)),
        "navidad": (nav - antes, nav, bau - dias(1)),
        "bautismo": (bau - antes, bau, bau),
        "cuaresma": (pas - dias(46) - antes, pas - dias(46), pas - dias(1)),
        # Una semana más de preventa: en Semana Santa no se publica Pascua.
        "pascua": (pas - dias(7) - antes, pas, pas + dias(48)),
        "pentecostes": (pas + dias(49) - antes, pas + dias(49), pas + dias(49)),
    }


def anio_liturgico(d):
    return d.year + (d.month >= 11)


def vigentes(d):
    """{tiempo: (preventa, fiesta, fin)} de las campañas activas ese día."""
    y = anio_liturgico(d)  # una preventa puede empezar en el año litúrgico anterior al de su fiesta
    return {t: c for a in (y, y + 1) for t, c in campanias(a).items() if c[0] <= d <= c[2]}


def plan(y):
    """{fecha: (tiempo, número de publicación dentro del tiempo)}. El día de la fiesta sale esa fiesta;
    si no, la campaña que hace más que no sale."""
    pas, cuenta, res, ultimo = pascua(y), {}, {}, {}
    d = date(y - 1, 11, 1)
    while d <= date(y, 10, 31):
        falta = (pas - d).days
        if d.weekday() in DIAS and falta not in (1, 2):  # Viernes y Sábado Santo no se publica
            camp = vigentes(d)
            if 0 < falta <= 7:
                camp = {"cuaresma": camp["cuaresma"]}
            sola = [t for t in camp if FESTIVIDADES.get(t, {}).get("sola")]
            pausa = timedelta(2 if sola else 3)  # para no repetir la misma campaña muy seguido
            act = [t for t in camp if camp[t][1] == d] or [t for t in sola or camp if d - ultimo.get(t, date.min) >= pausa]
            if act:
                t = min(act, key=lambda x: ultimo.get(x, date.min))
                res[d] = (t, cuenta.get(t, 0))
                cuenta[t], ultimo[t] = cuenta.get(t, 0) + 1, d
        d += timedelta(1)
    return res


def formato(tiempo, k):
    n = len(HISTORIAS[tiempo])
    return "carrusel" if (k + k // n) % 2 else "reel"  # al repetirse una historia, cambia de formato


# ---------- Texto ----------
def epigrafe(d, tiempo, historia):
    titulo, _, _, relato, p1, f1, p2, f2, _, cierre = historia
    ini = vigentes(d)[tiempo][1]
    y = anio_liturgico(ini)
    ciclo = y % 3 - 1 if y % 3 else 2  # 0=A 1=B 2=C
    faltan = (ini - d).days
    fecha = f"{ini.day} de {MESES[ini.month - 1]}"
    aviso = f"🗓️ {'Falta 1 día' if faltan == 1 else f'Faltan {faltan} días'} para {NOMBRES[tiempo]} ({fecha})." if faltan > 0 else f"🗓️ Vivimos {NOMBRES[tiempo]}."
    # Con menos de 10 días no se da a entender que el pedido llega para la fecha.
    aviso += " Ya estamos tomando pedidos." if faltan >= 10 else " Consultanos el plazo de entrega para tu grupo."
    fiesta = FESTIVIDADES.get(tiempo)
    quienes = fiesta["para"] if fiesta else "parroquia, coro, catequesis, retiro o misión"
    producto = (fiesta or {}).get("producto") or (f"👕 Un mismo diseño para todo el grupo: {quienes}. "
                                                  "Remeras de varios colores y buzos canguro negros, impresos a pedido.")
    lectura = f"📖 {EVANGELIO[tiempo][ciclo]} · Año litúrgico {'ABC'[ciclo]}\n\n" if tiempo in EVANGELIO else ""
    origen = "Historia de ficción" if fiesta else "Animación inspirada en el Evangelio y la tradición"
    return (f"{titulo}\n\n{relato}\n\n{p1}: «{f1}»\n{p2}: «{f2}»\n\n{cierre}\n\n{lectura}{aviso}\n{producto}\n"
            f"🔗 {(fiesta or {}).get('cierre', CIERRE)}. Grupos por WhatsApp: +{WHATSAPP}\n\n"
            f"{origen}. Animación creada con IA; el producto exacto es el de la placa final.\n\n"
            f"{HASHTAGS[tiempo]} #TownEstiloUrbano {'#Personalizados' if fiesta else '#RemerasCatólicas #GrupoParroquial'}")


# ---------- Imágenes ----------
def png(img, lado=504):  # el modelo pide referencias menores a 512x512
    img = img.copy()
    img.thumbnail((lado, lado))
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


def generar_imagen(prompt, refs, ancho, alto, seed):
    url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/{MODELO}"
    campos = {k: (None, str(v)) for k, v in dict(prompt=prompt, width=ancho, height=alto).items()}
    campos |= {f"input_image_{i}": (f"{i}.png", png(r), "image/png") for i, r in enumerate(refs)}
    for intento in range(3):
        campos["seed"] = (None, str(seed + intento))
        r = requests.post(url, headers={"Authorization": f"Bearer {os.environ['CF_API_TOKEN']}"}, files=campos, timeout=180)
        if r.ok:
            return Image.open(io.BytesIO(base64.b64decode(r.json()["result"]["image"]))).convert("RGB")
        print(f"Cloudflare {r.status_code}: {r.text[:300]}")
        if r.status_code in (400, 401, 403):
            break
        time.sleep(15)
    raise SystemExit("No se pudo generar la imagen. No se publica nada.")


def escenas(historia, diseno, vertical, n, gente, objeto):
    """Cinco dibujos: apertura, personaje 1, personaje 2, desenlace y el grupo de hoy con la estampa."""
    _, lugar, inicio, _, p1, _, p2, _, final, _ = historia
    ancho, alto = (720, 1280) if vertical else (896, 1120)  # 1 MP o menos: entra en el cupo diario gratis
    fondo = Image.new("RGB", diseno.size, "white")
    fondo.paste(diseno, mask=diseno.getchannel("A"))
    d1, d2 = PERSONAJES[p1][1], PERSONAJES[p2][1]

    def dibujar(prompt, refs, i):
        return generar_imagen(f"{prompt} {ESTILO}", refs, ancho, alto, n + i)

    a = dibujar(f"Close-up of {d1}, speaking with emotion. Location: {lugar}.", [], 0)
    b = dibujar(f"Close-up of {d2}, answering with emotion. Same drawing style as image 0. Location: {lugar}.", [a], 1)
    elenco = f"Characters: the person of image 0 is {d1}; the person of image 1 is {d2}. Same faces, clothes and drawing style."
    apertura = dibujar(f"Wide shot: {inicio}. {elenco} Location: {lugar}.", [a, b], 2)
    desenlace = dibujar(f"Medium shot: {final}. {elenco} Location: {lugar}.", [a, b], 3)
    if objeto:
        puesto = ("On the table there are several personalized kindergarten sets like the one in image 0: placemats, bib, mug, plate and spoon "
                  "with the same farm illustration.")
    else:
        puesto = ("They wear modern t-shirts in white, burgundy, navy, sand and olive, and some wear hoodies with a kangaroo pocket, always black. "
                  "Every t-shirt and hoodie has the same large front print, which reproduces exactly the arched illustration of image 0, "
                  "same shapes, colors and lettering, flat, sharp and fully visible.")
    grupo = dibujar(f"Present day: a large joyful group, {gente}, facing the camera. {puesto} Same drawing style as image 1.", [fondo, a], 4)
    return [apertura, a, b, desenlace, grupo]


def letra(tam, peso=600):
    f = ImageFont.truetype(str(RAIZ / "fuentes/Lora.ttf"), tam)
    f.set_variation_by_axes([peso])
    return f


def renglones(draw, texto, fuente, ancho):
    res = [""]
    for palabra in texto.split():
        prueba = f"{res[-1]} {palabra}".strip()
        if draw.textlength(prueba, font=fuente) > ancho and res[-1]:
            res.append(palabra)
        else:
            res[-1] = prueba
    return res


def capa_texto(texto, w, h, tam, titulo=None):
    """Capa transparente con el subtítulo abajo y, en la apertura, el título arriba."""
    capa = Image.new("RGBA", (w, h))
    dr = ImageDraw.Draw(capa)
    f = letra(tam)
    lineas = renglones(dr, texto, f, w - 160)
    paso = int(tam * 1.28)
    # En reels Instagram tapa la parte de abajo con su interfaz.
    y = h - (430 if h > 1400 else 100) - paso * len(lineas)
    for fila in range(max(0, y - 220), h):
        dr.line([(0, fila), (w, fila)], fill=(15, 10, 20, min(205, int((fila - y + 220) * 0.75))))
    for l in lineas:
        dr.text((w / 2, y), l, font=f, fill="white", anchor="ma")
        y += paso
    if titulo:
        f, y = letra(92, 700), 230 if h > 1400 else 70
        for l in renglones(dr, titulo, f, w - 160):
            dr.text((w / 2, y), l, font=f, fill="white", anchor="ma", stroke_width=7, stroke_fill="#3A2A4A")
            y += 112
    return capa


REMERA = [(-60, -300), (-150, -270), (-300, -120), (-215, -35), (-165, -85), (-165, 320), (165, 320), (165, -85),
          (215, -35), (300, -120), (150, -270), (60, -300), (35, -272), (0, -262), (-35, -272)]
BUZO = [(-70, -290), (-160, -262), (-235, -150), (-300, 235), (-225, 255), (-178, -20), (-178, 320), (178, 320), (178, -20),
        (225, 255), (300, 235), (235, -150), (160, -262), (70, -290)]


def placa_final(diseno, w, h, cta, producto=None):
    """El producto real, sin IA: la foto, o la estampa sobre remeras de colores y un buzo negro."""
    esc = 2
    img = Image.new("RGB", (w * esc, h * esc), "#F4EDE0")
    dr = ImageDraw.Draw(img)
    cy = h * 0.4
    if producto:
        lado = 900 * esc
        foto = ImageOps.fit(diseno.convert("RGB"), (lado, lado), Image.LANCZOS)
        marco = Image.new("L", (lado, lado))
        ImageDraw.Draw(marco).rounded_rectangle((0, 0, lado, lado), 48 * esc, fill=255)
        img.paste(foto, (int(w * esc - lado) // 2, int((cy - 460) * esc)), marco)
    prendas = [] if producto else [(w * .22, cy - 190, .62, "#7A1F2B", REMERA), (w * .78, cy - 180, .64, "#17171A", BUZO), (w * .5, cy + 120, 1.02, "#FFFFFF", REMERA)]
    for x, y, s, color, forma in prendas:
        def pt(a, b):
            return (x + a * s) * esc, (y + b * s) * esc
        buzo = forma is BUZO
        if buzo:  # capucha
            dr.ellipse((*pt(-105, -385), *pt(105, -215)), fill="#17171A", outline="#4A4A50", width=4)
            dr.ellipse((*pt(-62, -350), *pt(62, -232)), fill="#2B2B30")
        p = [pt(a, b) for a, b in forma]
        dr.polygon(p, fill=color)
        dr.line(p + p[:1], fill="#4A4A50" if buzo else "#CFC4B2", width=4, joint="curve")
        if buzo:  # bolsillo canguro y cordones
            dr.line([pt(-120, 300), pt(-120, 225), pt(-80, 165), pt(80, 165), pt(120, 225), pt(120, 300)], fill="#5A5A62", width=4, joint="curve")
            for lado in (-28, 28):
                dr.line([pt(lado, -262), pt(lado, -175)], fill="#D8D8DC", width=5)
        ancho = int((195 if not buzo else 185) * s * esc)
        e = diseno.resize((ancho, ancho * diseno.height // diseno.width), Image.LANCZOS)
        img.paste(e, (int(x * esc - ancho / 2), int((y - (185 if not buzo else 95) * s) * esc)), e)
    img = img.resize((w, h), Image.LANCZOS)
    dr = ImageDraw.Draw(img)
    l1, l2 = producto or ("Un mismo diseño para todo tu grupo", "Remeras de varios colores y buzos canguro negros")
    y = cy + 510
    for texto, tam, peso in ((l1, 54, 700), (l2, 36, 500), (cta, 50, 700), (MARCA, 34, 500)):
        dr.text((w / 2, y), texto, font=letra(tam, peso), fill="#2B2230", anchor="ma")
        y += tam * 1.55
    return img


# ---------- Reel ----------
def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def animar(foto, movimiento):
    """Video con IA en un Space gratuito de Hugging Face. Devuelve None si no hay cupo o no responde."""
    from gradio_client import Client, handle_file
    for intento in range(3):
        try:
            job = Client(HF_SPACE, token=os.environ["HF_TOKEN"], verbose=False).submit(
                handle_file(str(foto)), f"2D animated film, {movimiento}, soft wind in hair and clothes, drawing style stays unchanged",
                6, "photorealistic, distorted faces, extra limbs, morphing, text, fast motion", 3.5, 1, 1, 42, True, api_name="/generate_video")
            r = job.result(timeout=300)[0]
            return r["video"] if isinstance(r, dict) else r
        except Exception as e:  # servicio de terceros: cualquier falla cae al movimiento de cámara
            print(f"Hugging Face, intento {intento + 1}: {type(e).__name__}: {str(e)[:200]}")
    return None


def locutar(frases, tmp):
    """[(voz, texto)] -> [(wav, segundos)], con Kokoro (gratuito, corre en el mismo servidor)."""
    import soundfile
    from kokoro_onnx import Kokoro
    k, res = Kokoro(str(VOZ / "kokoro-v1.0.int8.onnx"), str(VOZ / "voices-v1.0.bin")), []
    for i, (voz, texto) in enumerate(frases):
        muestras, hz = k.create(texto, voice=voz, speed=0.92, lang="es-419")
        soundfile.write(tmp / f"v{i}.wav", muestras, hz)
        res.append((tmp / f"v{i}.wav", len(muestras) / hz))
    return res


def voces(p1, p2):
    """(narrador, personaje 1, personaje 2). Dos hombres nunca comparten voz."""
    g1, g2 = PERSONAJES[p1][0], PERSONAJES[p2][0]
    v1 = "ef_dora" if g1 == "f" else "em_alex"
    v2 = "ef_dora" if g2 == "f" else ("em_santa" if g1 == "m" else "em_alex")
    narra = "em_santa" if "f" in (g1, g2) else "ef_dora"
    return narra, v1, v2


def armar_reel(fotos, historia, final, cta, musica, destino):
    titulo, _, inicio, relato, p1, f1, p2, f2, desenlace, cierre = historia
    narra, v1, v2 = voces(p1, p2)
    # (imagen, movimiento, voz, frase); el desenlace va sin voz para que respire
    tomas = [(fotos[0], inicio, narra, relato), (fotos[1], "the character speaks and blinks", v1, f1),
             (fotos[2], "the character speaks and blinks", v2, f2), (fotos[3], desenlace, None, ""),
             (fotos[4], "the crowd smiles and waves gently, prints stay unchanged", narra, cierre), (final, None, narra, cta + ".")]
    seguir = bool(os.environ.get("HF_TOKEN"))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        audios = iter(locutar([(v, t) for _, _, v, t in tomas if v], tmp))
        clips = []
        for i, (foto, movimiento, voz, frase) in enumerate(tomas):
            f, capa, clip = tmp / f"{i}.png", tmp / f"t{i}.png", tmp / f"{i}.mov"
            wav, seg = next(audios) if voz else (None, 2.6)
            n = round(max(3.0, seg + 0.8) * 30)
            foto.save(f)
            es_final = movimiento is None
            (Image.new("RGBA", (1080, 1920)) if es_final or not frase else
             capa_texto(frase, 1080, 1920, 62, titulo if i == 0 else None)).save(capa)
            video = animar(f, movimiento) if seguir and not es_final else None
            seguir = bool(video)  # si falló una vez, no insiste con las demás
            if video:  # clip de 3,5 s: se estira hasta 1,5 veces y, si falta, se congela el último cuadro
                base = (f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setpts={min(1.5, max(1, n / 105)):.3f}*PTS,"
                        f"fps=30,tpad=stop_mode=clone:stop_duration=10")
            elif es_final:
                base = f"loop={n}:1:0,fps=30,setpts=N/30/TB"
            else:
                base = f"scale=2160:3840,zoompan=z='1+{0.09 / n:.6f}*on':d={n}:x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':s=1080x1920:fps=30"
            sonido = ["-i", wav] if wav else ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono"]
            ffmpeg("-i", video or f, "-i", capa, *sonido, "-filter_complex",
                   f"[0:v]{base},setsar=1[v];[v][1:v]overlay,format=yuv420p[o];[2:a]aresample=48000,adelay=250,apad[a]", "-map", "[o]", "-map", "[a]",
                   "-frames:v", n, "-t", n / 30, "-r", 30, "-c:v", "libx264", "-crf", 19, "-c:a", "pcm_s16le", "-ac", 1, clip)
            clips.append((clip, n / 30))
        lista = tmp / "lista.txt"
        lista.write_text("".join(f"file '{c}'\n" for c, _ in clips))
        seg = sum(s for _, s in clips)
        ffmpeg("-f", "concat", "-safe", 0, "-i", lista, "-stream_loop", -1, "-i", musica, "-t", seg, "-filter_complex",
               f"[1:a]volume=0.22,afade=t=out:st={seg - 2}:d=2[m];[0:a]volume=1.4,aformat=channel_layouts=stereo[v];"
               "[v][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]",
               "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-ar", 48000, "-movflags", "+faststart", destino)


# ---------- Instagram ----------
def ig(metodo, ruta, **datos):
    r = requests.request(metodo, f"{GRAPH}/{ruta}", headers={"Authorization": f"Bearer {os.environ['IG_TOKEN']}"},
                         **{"params" if metodo == "GET" else "data": datos}, timeout=60)
    if not r.ok:
        raise SystemExit(f"Instagram {r.status_code}: {r.text[:500]}")
    return r.json()


def esperar(contenedor):
    for _ in range(40):
        estado = ig("GET", contenedor, fields="status_code")["status_code"]
        if estado == "FINISHED":
            return
        if estado in ("ERROR", "EXPIRED"):
            break
        time.sleep(15)
    raise SystemExit(f"Instagram no pudo procesar el archivo ({estado}).")


def subir_fotos(fotos):
    """Instagram descarga las fotos de una URL pública: van a la rama `media`, que se pisa en cada publicación."""
    repo = os.environ["GITHUB_REPOSITORY"]
    with tempfile.TemporaryDirectory() as tmp:
        def git(*a):
            return subprocess.run(["git", "-C", tmp, "-c", "user.name=bot", "-c", "user.email=bot@users.noreply.github.com", *a],
                                  check=True, capture_output=True, text=True).stdout.strip()
        git("init", "-q")
        for f in fotos:
            (Path(tmp) / f.name).write_bytes(f.read_bytes())
        git("add", ".")
        git("commit", "-qm", "media")
        git("push", "-qf", f"https://x-access-token:{os.environ['GITHUB_TOKEN']}@github.com/{repo}.git", "HEAD:refs/heads/media")
        sha = git("rev-parse", "HEAD")
    return [f"https://raw.githubusercontent.com/{repo}/{sha}/{f.name}" for f in fotos]


def publicar(tipo, archivos, texto):
    cuenta = os.environ["IG_USER_ID"]
    if tipo == "carrusel":
        hijos = [ig("POST", f"{cuenta}/media", image_url=u, is_carousel_item="true")["id"] for u in subir_fotos(archivos)]
        for h in hijos:
            esperar(h)
        cont = ig("POST", f"{cuenta}/media", media_type="CAROUSEL", children=",".join(hijos), caption=texto, is_ai_generated="true")["id"]
    else:
        cont = ig("POST", f"{cuenta}/media", media_type="REELS", upload_type="resumable", caption=texto, is_ai_generated="true")["id"]
        video = archivos[0].read_bytes()
        r = requests.post(f"https://rupload.facebook.com/ig-api-upload/{GRAPH.rsplit('/', 1)[1]}/{cont}", data=video, timeout=300,
                          headers={"Authorization": f"OAuth {os.environ['IG_TOKEN']}", "offset": "0", "file_size": str(len(video))})
        if not r.ok:
            raise SystemExit(f"Instagram {r.status_code}: {r.text[:500]}")
    esperar(cont)
    return ig("POST", f"{cuenta}/media_publish", creation_id=cont)["id"]


# ---------- Principal ----------
def generar(d, tiempo, k):
    historia = HISTORIAS[tiempo][k % len(HISTORIAS[tiempo])]
    disenos = sorted((RAIZ / "disenos" / tiempo).glob("*.*g"))
    diseno = Image.open(disenos[k % len(disenos)]).convert("RGBA")
    titulo, _, _, relato, _, f1, _, f2, _, cierre = historia
    tipo = formato(tiempo, k)
    SALIDA.mkdir(exist_ok=True)
    texto = epigrafe(d, tiempo, historia)
    (SALIDA / "epigrafe.txt").write_text(texto, encoding="utf-8")
    fiesta = FESTIVIDADES.get(tiempo, {})
    placa, cta = fiesta.get("placa"), fiesta.get("cierre", CIERRE)
    fotos = escenas(historia, diseno, tipo == "reel", d.toordinal(),
                    fiesta.get("grupo", "adult parishioners of all ages standing together outside a parish church"), bool(placa))
    if tipo == "reel":
        musicas = sorted(p for p in (RAIZ / "musica").iterdir() if p.suffix in (".mp3", ".m4a", ".wav"))
        destino = SALIDA / "reel.mp4"
        armar_reel(fotos, historia, placa_final(diseno, 1080, 1920, cta, placa), cta, musicas[k % len(musicas)], destino)
        return tipo, [destino], texto
    archivos = []
    for i, foto in enumerate(fotos + [placa_final(diseno, 1080, 1350, cta, placa)]):
        foto = foto.resize((1080, 1350), Image.LANCZOS)
        if i in (0, 1, 2, 4):
            capa = capa_texto((relato, f1, f2, "", cierre)[i], 1080, 1350, 56, titulo if i == 0 else None)
            foto.paste(capa, mask=capa)
        archivos.append(SALIDA / f"{i + 1}.jpg")
        foto.save(archivos[-1], quality=92)
    return tipo, archivos, texto


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", type=date.fromisoformat)
    ap.add_argument("--calendario", action="store_true")
    a = ap.parse_args()
    hoy = datetime.now(ZoneInfo("America/Argentina/Cordoba")).date()
    d = a.fecha or hoy
    agenda = plan(anio_liturgico(d))
    if a.calendario:
        for f, (t, k) in agenda.items():
            print(f"{f:%d/%m/%Y}  {t:<20} {formato(t, k):<9} {HISTORIAS[t][k % len(HISTORIAS[t])][0]}")
        return
    if d not in agenda:
        print(f"{d}: no toca publicar.")
        return
    real = os.environ.get("PUBLICAR") == "true" and not a.fecha
    if real and any(f["fecha"] == str(d) for f in csv.DictReader(REGISTRO.open(encoding="utf-8"))):
        print(f"{d}: ya se publicó.")
        return
    tiempo, k = agenda[d]
    tipo, archivos, texto = generar(d, tiempo, k)
    print(f"{d}: {tipo} de {tiempo} generado.")
    if real:
        media = publicar(tipo, archivos, texto)
        with REGISTRO.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([d, tiempo, tipo, media])
        print(f"Publicado: {media}")


if __name__ == "__main__":
    main()
