"""Genera y publica en Instagram el contenido del día según el año litúrgico.

  python publicar.py                      genera lo de hoy (publica solo si PUBLICAR=true)
  python publicar.py --fecha 2027-02-16   vista previa de otra fecha, nunca publica
  python publicar.py --calendario         muestra el plan del año litúrgico
"""
import argparse, base64, csv, hashlib, io, os, subprocess, tempfile, time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import requests
import soundfile
from PIL import Image, ImageDraw, ImageFont, ImageOps

import animacion
from contenido import ANIMO, CIERRE, CUENTA_IG, DIAS, ESCENAS, FESTIVIDADES, GANCHOS, HISTORIAS, MARCA, NARRADORA, PERSONALIZADOS, PERSONAJES, PROPIO, TONO_VOZ, WHATSAPP

RAIZ = Path(__file__).parent
SALIDA = RAIZ / "salida"
REGISTRO = RAIZ / "publicados.csv"
ANTICIPO = 25  # días de preventa antes de cada tiempo
VOCES = RAIZ / "voces"  # cada frase se genera una sola vez y queda guardada en el repo
MODELOS_VOZ = ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"]
GRAPH = "https://graph.facebook.com/v26.0"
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

    fiestas = {t: (dia(f["fecha"]) - dias(f.get("antes", ANTICIPO)), dia(f["fecha"]), dia(f["fecha"])) for t, f in FESTIVIDADES.items() if not f.get("manual")}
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


def turno_personalizado(d):
    """Número de publicación diaria de personalizados: k % n es la historia y k // n, cuántas veces ya salió."""
    n, dia = len(HISTORIAS["personalizado"]), (d - date(2026, 12, 24)).days
    if d.month == 12 and d.day >= 24 and dia % 2 == 0 and d.year == 2026:  # shortcut: el diseño de fin de año dice 2027; para otro año, cambiar los PNG de la carpeta 00 y esta línea
        return n * (dia // 2)
    return n * (dia // (n - 1)) + dia % (n - 1) + 1


def formato(tiempo, k):
    n = len(HISTORIAS[tiempo])
    return "carrusel" if (k + k // n) % 2 else "reel"  # al repetirse una historia, cambia de formato


# ---------- Texto ----------
def epigrafe(d, tiempo, historia):
    titulo, relato, p1, f1, p2, f2, cierre = historia
    fiesta = FESTIVIDADES.get(tiempo)
    ini = d if fiesta and fiesta.get("manual") else vigentes(d)[tiempo][1]
    y = anio_liturgico(ini)
    ciclo = y % 3 - 1 if y % 3 else 2  # 0=A 1=B 2=C
    faltan = (ini - d).days
    fecha = f"{ini.day} de {MESES[ini.month - 1]}"
    aviso = f"🗓️ {'Falta 1 día' if faltan == 1 else f'Faltan {faltan} días'} para {NOMBRES[tiempo]} ({fecha})." if faltan > 0 else f"🗓️ Vivimos {NOMBRES[tiempo]}."
    # Con menos de 10 días no se da a entender que el pedido llega para la fecha.
    aviso += " Ya estamos tomando pedidos." if faltan >= 10 else " Consultanos el plazo de entrega para tu grupo."
    aviso = (fiesta or {}).get("aviso", aviso)
    quienes = fiesta.get("para") if fiesta else "parroquia, coro, catequesis, retiro o misión"
    producto = (fiesta or {}).get("producto") or (f"👕 Un mismo diseño para todo el grupo: {quienes}. "
                                                  "Remeras de varios colores y buzos canguro negros, impresos a pedido.")
    lectura = f"📖 {EVANGELIO[tiempo][ciclo]} · Año litúrgico {'ABC'[ciclo]}\n\n" if tiempo in EVANGELIO else ""
    origen = "Historia de ficción" if fiesta else "Animación inspirada en el Evangelio y la tradición"
    etiquetas = HASHTAGS[tiempo]
    if titulo in PERSONALIZADOS:
        _, pregunta, propias = PERSONALIZADOS[titulo]
        titulo, cierre, etiquetas = GANCHOS[titulo], f"{cierre}\n\n{pregunta}", f"{propias} {etiquetas}"
    return (f"{titulo}\n\n{relato}\n\n{p1}: «{f1}»\n{p2}: «{f2}»\n\n{cierre}\n\n{lectura}{aviso}\n{producto}\n"
            f"🔗 {(fiesta or {}).get('cierre', CIERRE)}. {PROPIO}: escribinos por WhatsApp al +{WHATSAPP}\n\n"
            f"{origen}. Animación y voces hechas con herramientas de IA.\n\n"
            f"{etiquetas} #TownEstiloUrbano {'#Personalizados' if fiesta else '#RemerasCatólicas #GrupoParroquial'}")


# ---------- Imágenes ----------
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


def capa_texto(texto, w, h, tam, arriba=False):
    """Texto con contorno sobre fondo transparente, sin oscurecer el dibujo. Arriba, cuando abajo está la prenda."""
    capa = Image.new("RGBA", (w, h))
    dr = ImageDraw.Draw(capa)
    f = letra(tam, 700)
    lineas = renglones(dr, texto, f, w - 170)
    paso = int(tam * 1.22)
    reel = h > 1400  # en reels Instagram tapa los bordes con su interfaz
    y = (250 if reel else 80) if arriba else h - (440 if reel else 90) - paso * len(lineas)
    for l in lineas:
        dr.text((w / 2, y), l, font=f, fill="white", anchor="ma", stroke_width=round(tam * .11), stroke_fill="#2B1E33")
        y += paso
    return capa


REMERA = [(-60, -300), (-150, -270), (-300, -120), (-215, -35), (-165, -85), (-165, 320), (165, 320), (165, -85),
          (215, -35), (300, -120), (150, -270), (60, -300), (35, -272), (0, -262), (-35, -272)]
BUZO = [(-70, -290), (-160, -262), (-235, -150), (-300, 235), (-225, 255), (-178, -20), (-178, 320), (178, 320), (178, -20),
        (225, 255), (300, 235), (235, -150), (160, -262), (70, -290)]


def placa_final(diseno, w, h, cta, producto=None, laterales=None):
    """El producto real: la foto, o la estampa sobre remeras de colores y un buzo negro (con otros diseños si hay `laterales`)."""
    estampas = iter([*(laterales or [diseno, diseno]), diseno])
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
        e = next(estampas)
        alto_e = int((258 if not buzo else 245) * s * esc)
        ancho = alto_e * e.width // e.height
        e = e.resize((ancho, alto_e), Image.LANCZOS)
        img.paste(e, (int(x * esc - ancho / 2), int((y - (185 if not buzo else 95) * s) * esc)), e)
    img = img.resize((w, h), Image.LANCZOS)
    dr = ImageDraw.Draw(img)
    detalle = producto or "Remeras de varios colores y buzos canguro negros"
    y = cy + 510
    for texto, tam, peso in ((cta, 60, 700), (PROPIO, 48, 700), (detalle, 36, 500), (MARCA, 34, 500)):
        dr.text((w / 2, y), texto, font=letra(tam, peso), fill="#2B2230", anchor="ma")
        y += tam * 1.55
    return img


# ---------- Reel ----------
def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *map(str, args)], check=True)


def pedir_voz(voz, estilo, texto):
    """Audio WAV de Gemini TTS (capa gratuita: 3 pedidos por minuto)."""
    cuerpo = {"input": [{"type": "user_input", "content": [{"type": "text", "text": texto, "annotations": [{"type": "speech_metadata", "style": estilo}]}]}],
              "response_format": {"type": "audio"}, "generation_config": {"speech_config": [{"voice": voz}]}}
    for modelo in list(MODELOS_VOZ):
        for _ in range(4):
            r = requests.post("https://generativelanguage.googleapis.com/v1beta/interactions", headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                              json={"model": modelo, **cuerpo}, timeout=120)
            if r.ok:
                partes = [c["data"] for paso in r.json()["steps"] for c in paso.get("content", []) if c.get("data")]
                return b"".join(map(base64.b64decode, partes[:1]))
            print(f"Gemini {modelo} {r.status_code}: {r.text[:300]}")
            if r.status_code in (400, 401, 403):
                raise SystemExit("Gemini rechazó el pedido de voz: revisá GEMINI_API_KEY.")
            if "per day" in r.text:  # sin cupo hasta mañana: el resto de las frases va directo al otro modelo
                MODELOS_VOZ.remove(modelo)
                break
            time.sleep(25)
    raise SystemExit("No se pudieron generar las voces.")


def locutar(frases):
    """[((voz, matiz), texto)] -> [(archivo, muestras, hz)], sin los silencios de las puntas."""
    VOCES.mkdir(exist_ok=True)
    res = []
    for (voz, matiz), texto in frases:
        estilo = ", ".join(filter(None, (TONO_VOZ, matiz)))
        f = VOCES / (hashlib.sha1(f"{voz}|{estilo}|{texto}".encode()).hexdigest()[:16] + ".ogg")
        if not f.exists():
            x, hz = soundfile.read(io.BytesIO(pedir_voz(voz, estilo, texto)))
            suena = np.flatnonzero(np.abs(x) > .02)
            if not len(suena):
                raise SystemExit(f"Gemini devolvió un audio mudo para: {texto}")
            soundfile.write(f, x[max(0, suena[0] - hz // 20):suena[-1] + hz // 8], hz, format="OGG", subtype="VORBIS")
        res.append((f, *soundfile.read(f)))
    return res


def sin_voces(frases, tmp):
    """Reemplazo de locutar cuando Gemini falla: archivos mudos con un murmullo de muestra, para que la boca se mueva igual."""
    res, hz = [], 24000
    for i, (_, texto) in enumerate(frases):
        t = np.arange(int(hz * (.6 + .065 * len(texto)))) / hz  # tiempo para leer el subtítulo
        f = tmp / f"mudo{i}.wav"
        soundfile.write(f, np.zeros(len(t)), hz)
        res.append((f, np.sin(1300 * t) * np.sin(14 * t), hz))
    return res


def boca(x, hz, inicio):
    """Apertura de la boca (0 a 1) en cada momento, según el volumen de la voz, suavizada para que no tiemble."""
    k = hz // 100
    e = np.sqrt((x[:len(x) // k * k].reshape(-1, k) ** 2).mean(1))
    e = np.clip(e / np.percentile(e, 92), 0, 1)
    curva = np.hanning(15)
    e = np.convolve(np.pad(e, 10), curva / curva.sum(), "same")
    return lambda t: float(np.interp((t - inicio) * 100 + 10, np.arange(len(e)), e, 0, 0))


def armar_reel(escena, historia, cta, musica, destino):
    titulo, _, p1, f1, p2, f2, cierre = historia
    (v1, m1), (v2, m2) = PERSONAJES[p1], PERSONAJES[p2]
    a1, a2 = ANIMO[escena["pose"]], ANIMO[escena["final"]]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        frases = [(NARRADORA, GANCHOS[titulo]), ((v1, f"{m1}, {a1}".strip(", ")), f1), ((v2, f"{m2}, {a2}".strip(", ")), f2), (NARRADORA, cierre), (NARRADORA, f"{cta}. {PROPIO}.")]
        volumen = -34
        try:
            audio = locutar(frases)
        except (Exception, SystemExit) as e:  # sin voces sale igual: música más fuerte y subtítulos
            print(f"::warning::Reel sin voces: {e!r}")
            audio, volumen = sin_voces(frases, tmp), -18
        largo = [len(x) / hz for _, x, hz in audio]
        espera = [.35, .5, .5, .5, .5]  # silencio antes de cada frase
        dur = [max(2.8, largo[0] + 1), largo[1] + 1.1, largo[2] + 1.1, max(3, largo[3] + 1), 2.4, largo[4] + 1.2]
        textos = [(GANCHOS[titulo], 92, True), (f1, 68, False), (f2, 68, False), (cierre, 68, False), None if escena["producto"] else (escena["grupo"], 88, True), None]
        capas = [animacion.superficie(capa_texto(t[0], 1080, 1920, *t[1:])) if t else None for t in textos]
        mudo = tmp / "mudo.mp4"
        st = animacion.video(escena, [boca(audio[i][1], audio[i][2], espera[i]) for i in (1, 2)], capas, dur, mudo)
        arranca = [st[i] + e for i, e in zip((0, 1, 2, 3, 5), espera)]
        assert all(a + d < b for a, d, b in zip(arranca, largo, arranca[1:])), "hay voces superpuestas"
        total = st[-1] + dur[-1]
        filtros = [f"[{i + 1}:a]aresample=48000,highpass=f=70,loudnorm=I=-16:TP=-2:LRA=9,aresample=48000,adelay={int(a * 1000)}:all=1[s{i}]" for i, a in enumerate(arranca)]
        filtros.append(f"[6:a]aresample=48000,loudnorm=I={volumen},aresample=48000,afade=t=in:d=1,afade=t=out:st={total - 1.5:.2f}:d=1.5[m]")
        filtros.append("[m][s0][s1][s2][s3][s4]amix=inputs=6:duration=first:normalize=0,alimiter=limit=0.95,aformat=channel_layouts=stereo[a]")
        ffmpeg("-i", mudo, *[x for w, _, _ in audio for x in ("-i", w)], "-stream_loop", -1, "-i", musica, "-filter_complex", ";".join(filtros),
               "-map", "0:v", "-map", "[a]", "-t", f"{total:.3f}", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", destino)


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
    if tipo == "carrusel":
        hijos = [ig("POST", f"{CUENTA_IG}/media", image_url=u, is_carousel_item="true")["id"] for u in subir_fotos(archivos)]
        for h in hijos:
            esperar(h)
        cont = ig("POST", f"{CUENTA_IG}/media", media_type="CAROUSEL", children=",".join(hijos), caption=texto, is_ai_generated="true")["id"]
    else:
        cont = ig("POST", f"{CUENTA_IG}/media", media_type="REELS", upload_type="resumable", caption=texto, is_ai_generated="true")["id"]
        video = archivos[0].read_bytes()
        r = requests.post(f"https://rupload.facebook.com/ig-api-upload/{GRAPH.rsplit('/', 1)[1]}/{cont}", data=video, timeout=300,
                          headers={"Authorization": f"OAuth {os.environ['IG_TOKEN']}", "offset": "0", "file_size": str(len(video))})
        if not r.ok:
            raise SystemExit(f"Instagram {r.status_code}: {r.text[:500]}")
    esperar(cont)
    return ig("POST", f"{CUENTA_IG}/media_publish", creation_id=cont)["id"]


# ---------- Principal ----------
def preparar(tiempo, k, alto):
    """Todo lo que necesita animacion.py para dibujar la historia `k` de esa campaña, y la placa final."""
    i = k % len(HISTORIAS[tiempo])
    historia = HISTORIAS[tiempo][i]
    propio = tiempo == "personalizado"
    disenos = sorted((RAIZ / "disenos" / tiempo / (f"{i:02d}" if propio else "")).glob("*.*g"))
    diseno = Image.open(disenos[k % len(disenos)]).convert("RGBA")
    fiesta = FESTIVIDADES.get(tiempo, {})
    producto = fiesta.get("placa")
    todos = [diseno]
    if propio:  # cada prenda lleva un nombre distinto
        todos = [Image.open(f).convert("RGBA") for f in disenos]
        diseno = todos[3]
    placa = placa_final(diseno, 1080, alto, fiesta.get("cierre", CIERRE), producto, [todos[0], todos[2]] if len(todos) > 2 else None)
    lugar, cielo, quien, pose, objeto, final = ESCENAS[historia[0]]
    escena = {"set": animacion.Set(lugar, cielo), "set_grupo": animacion.Set(lugar if fiesta else "iglesia", cielo), "p1": historia[2], "p2": historia[4],
              "quien": quien, "pose": pose, "objeto": objeto, "final": final, "producto": bool(producto), "placa": animacion.superficie(placa),
              "estampas": [animacion.superficie(x.resize((480, 480 * x.height // x.width), Image.LANCZOS)) for x in todos],
              "grupo": PERSONALIZADOS[historia[0]][0] if propio else "Para todo tu grupo",
              "fuegos": tiempo == "anio-nuevo" or historia[0] == "Cada una con su nombre", "confeti": tiempo in ("carnaval", "egresados")}
    if lugar == "barca":
        escena["set_final"] = animacion.Set("lago", cielo)
    return historia, escena, placa


def generar(d, tiempo, k):
    tipo = formato(tiempo, k)
    historia, escena, placa = preparar(tiempo, k, 1920 if tipo == "reel" else 1350)
    SALIDA.mkdir(exist_ok=True)
    texto = epigrafe(d, tiempo, historia)
    (SALIDA / "epigrafe.txt").write_text(texto, encoding="utf-8")
    if tipo == "reel":
        musicas = sorted(p for p in (RAIZ / "musica").iterdir() if p.suffix in (".mp3", ".m4a", ".wav"))
        destino = SALIDA / "reel.mp4"
        armar_reel(escena, historia, FESTIVIDADES.get(tiempo, {}).get("cierre", CIERRE), musicas[k % len(musicas)], destino)
        return tipo, [destino], texto
    textos = [(GANCHOS[historia[0]], 88, True), (historia[3], 60, False), (historia[5], 60, False), (historia[6], 60, False), (escena["grupo"], 76, True)]
    laminas = [f.crop((0, 330, 1080, 1680)) for f in animacion.fotos(escena)]
    if escena["producto"]:
        laminas.pop()
    archivos = []
    for i, lamina in enumerate(laminas + [placa]):
        if i < len(laminas):
            capa = capa_texto(textos[i][0], 1080, 1350, *textos[i][1:])
            lamina.paste(capa, mask=capa)
        archivos.append(SALIDA / f"{i + 1}.jpg")
        lamina.save(archivos[-1], quality=92)
    return tipo, archivos, texto


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", type=date.fromisoformat)
    ap.add_argument("--calendario", action="store_true")
    ap.add_argument("--campania", choices=[t for t, f in FESTIVIDADES.items() if f.get("manual")], help="campaña manual")
    ap.add_argument("--publicar", action="store_true", help="con --campania: publica ahora")
    a = ap.parse_args()
    hoy = datetime.now(ZoneInfo("America/Argentina/Cordoba")).date()
    d = a.fecha or hoy
    agenda = plan(anio_liturgico(d))
    if a.calendario:
        for f, (t, k) in agenda.items():
            print(f"{f:%d/%m/%Y}  {t:<20} {formato(t, k):<9} {HISTORIAS[t][k % len(HISTORIAS[t])][0]}")
        return
    if os.environ.get("IG_TOKEN"):  # se revisa todos los días, así un problema se ve antes de que toque publicar
        print("Conectado a Instagram como @" + ig("GET", CUENTA_IG, fields="username")["username"])
    if a.campania:
        if (pascua(d.year) - d).days in (1, 2):
            print(f"{d}: Viernes y Sábado Santo no se publica.")
            return
        agenda[d] = (a.campania, turno_personalizado(d))
    if d not in agenda:
        print(f"{d}: no toca publicar.")
        return
    real = os.environ.get("PUBLICAR") == "true" and not a.fecha and (a.publicar or not a.campania)
    tiempo, k = agenda[d]
    if real and any((f["fecha"], f["tiempo"]) == (str(d), tiempo) for f in csv.DictReader(REGISTRO.open(encoding="utf-8"))):
        print(f"{d}: ya se publicó.")
        return
    tipo, archivos, texto = generar(d, tiempo, k)
    print(f"{d}: {tipo} de {tiempo} generado.")
    if real:
        media = publicar(tipo, archivos, texto)
        with REGISTRO.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([d, tiempo, tipo, media])
        print(f"Publicado: {media}")


if __name__ == "__main__":
    main()
