"""Genera y publica en Instagram el contenido del día según el año litúrgico.

  python publicar.py                      genera lo de hoy (publica solo si PUBLICAR=true)
  python publicar.py --fecha 2027-02-16   vista previa de otra fecha, nunca publica
  python publicar.py --calendario         muestra el plan del año litúrgico
"""
import argparse, base64, csv, functools, hashlib, json, io, os, subprocess, tempfile, time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import requests
import soundfile
from PIL import Image, ImageDraw, ImageFont, ImageOps

import animacion
import motor3d
import paracaidas
from contenido import ANIMO, CIERRE, CITAS, CUENTA_IG, DIAS, ESCENAS, FESTIVIDADES, FOLKLORE, GANCHOS, HISTORIAS, MARCA, MUJERES, NARRADORA, NOMBRES_PROPIOS, PERSONALIZADOS, PERSONAJES, PROPIO, RELIGIOSAS, TENSION, TONO_VOZ, WHATSAPP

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
    titulo, (inicio, nudo, desenlace), p1, f1, p2, f2, cierre = historia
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
    lectura = f"📖 Esta historia: {CITAS[titulo]}\n" if titulo in CITAS else ""
    lectura += f"📖 Evangelio del tiempo: {EVANGELIO[tiempo][ciclo]} · Año litúrgico {'ABC'[ciclo]}\n\n" if tiempo in EVANGELIO else "\n" if lectura else ""
    origen = "Historia de ficción" if titulo not in CITAS else "Animación inspirada en el Evangelio y la tradición"
    etiquetas = HASHTAGS[tiempo]
    if titulo in PERSONALIZADOS:
        _, pregunta, propias = PERSONALIZADOS[titulo]
        titulo, etiquetas = GANCHOS[titulo], f"{propias} {etiquetas}"
    else:
        pregunta = "¿A quién le mandarías esta historia? Etiquetalo 👇"
    cierre += f"\n\n{pregunta}"
    return (f"{titulo}\n\n{inicio} {nudo}\n\n{p1}: «{f1}»\n{p2}: «{f2}»\n\n{desenlace} {cierre}\n\n{lectura}{aviso}\n{producto}\n"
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
    lineas = [l for parrafo in texto.split("\n") for l in renglones(dr, parrafo, f, w - 170)]
    paso = int(tam * 1.22)
    reel = h > 1400  # en reels Instagram tapa los bordes con su interfaz
    y = (250 if reel else 80) if arriba else h - (440 if reel else 90) - paso * len(lineas)
    for l in lineas:
        dr.text((w / 2, y), l, font=f, fill="white", anchor="ma", stroke_width=round(tam * .11), stroke_fill="#2B1E33")
        y += paso
    return capa


def rotulo(nombre):
    """Cartelito con el nombre de un personaje."""
    f = ImageFont.truetype(str(RAIZ / "fuentes/Figtree.ttf"), 46)
    f.set_variation_by_axes([800])
    ancho = int(f.getlength(nombre)) + 64
    im = Image.new("RGBA", (ancho * 2, 168))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle((6, 6, ancho * 2 - 6, 162), 48, fill="#8E2F3C", outline="#FFF7E6", width=8)
    dr.text((ancho, 84), nombre, font=f.font_variant(size=92), fill="#FFF7E6", anchor="mm", stroke_width=2, stroke_fill="#FFF7E6")
    return animacion.superficie(im.resize((ancho, 84), Image.LANCZOS))


def subtitulos(x, hz, hablado, mostrado, espera, arriba, palabra=False):
    """[(segundo, dibujo, y)]: de a pocas palabras, con la que se está diciendo en color. El tiempo de cada palabra sale de la parte del audio con voz."""
    frase, _, cita = mostrado.partition("\n")
    grupos, pos = [[]], 0
    for p in frase.split():
        if grupos[-1] and (len(grupos[-1]) == (1 if palabra else 4) or len(" ".join(q for q, _ in grupos[-1])) + len(p) > 19 or grupos[-1][-1][0][-1] in ".,:;!?…»"):
            grupos.append([])
        grupos[-1].append((p, pos))
        pos += len(p) + 1
    k = hz // 100
    e = np.sqrt((x[:len(x) // k * k].reshape(-1, k) ** 2).mean(1))
    voz = np.cumsum(e > .06 * e.max())
    def cuando(c): return espera + np.searchsorted(voz, voz[-1] * c / (len(hablado) + 1)) / 100
    tam = 150 if palabra else 104 if arriba else 88
    f = ImageFont.truetype(str(RAIZ / "fuentes/Figtree.ttf"), tam)
    f.set_variation_by_axes([800])
    def dibujar(palabras, activa):
        lineas = [[]]
        for i, p in enumerate(palabras):
            if lineas[-1] and f.getlength(" ".join(q for _, q in [*lineas[-1], (i, p)])) > 900:
                lineas.append([])
            lineas[-1].append((i, p))
        paso = int(tam * 1.16)
        im = Image.new("RGBA", (1080, paso * len(lineas) + 40))
        dr = ImageDraw.Draw(im)
        for n, l in enumerate(lineas):
            px = 540 - f.getlength(" ".join(q for _, q in l)) / 2
            for i, p in l:
                dr.text((px, 14 + n * paso), p, font=f, fill="#FFC94D" if i == activa else "white" if i < activa else "#B9B2C4", stroke_width=11, stroke_fill="#2B1E33")
                px += f.getlength(p + " ")
        return animacion.superficie(im), 270 if arriba else 1420 - im.height // 2
    res = [(cuando(c), *dibujar([q for q, _ in g], i)) for g in grupos for i, (_, c) in enumerate(g)]
    res[0] = (0 if espera < .3 else animacion.FUNDIDO, *res[0][1:])  # nunca durante el fundido, para que no se pisen dos textos
    return res + [(cuando(pos), *dibujar([cita.strip("()")], 0))] if cita else res


REMERA = [(-60, -300), (-150, -270), (-300, -120), (-215, -35), (-165, -85), (-165, 320), (165, 320), (165, -85),
          (215, -35), (300, -120), (150, -270), (60, -300), (35, -272), (0, -262), (-35, -272)]
BUZO = [(-70, -290), (-160, -262), (-235, -150), (-300, 235), (-225, 255), (-178, -20), (-178, 320), (178, 320), (178, -20),
        (225, 255), (300, 235), (235, -150), (160, -262), (70, -290)]


def placa_final(diseno, w, h, cta, producto=None, laterales=None, solo=None, frente="#FFFFFF", tinta="#2B2230"):
    """El producto real: la foto, o la estampa sobre remeras de colores y un buzo negro (con otros diseños si hay `laterales`).
    `solo` dibuja una única pieza sobre fondo transparente (0 a 2 prendas, 3 a 6 textos), para animarlas por separado."""
    estampas = iter([*(laterales or [diseno, diseno]), diseno])
    esc = 2
    img = Image.new("RGB", (w * esc, h * esc), "#F4EDE0") if solo is None else Image.new("RGBA", (w * esc, h * esc), (244, 237, 224, 0))
    dr = ImageDraw.Draw(img)
    cy = h * 0.4
    if producto and solo in (None, 0):
        lado = 900 * esc
        foto = ImageOps.fit(diseno.convert("RGB"), (lado, lado), Image.LANCZOS)
        marco = Image.new("L", (lado, lado))
        ImageDraw.Draw(marco).rounded_rectangle((0, 0, lado, lado), 48 * esc, fill=255)
        img.paste(foto, (int(w * esc - lado) // 2, int((cy - 460) * esc)), marco)
    prendas = [] if producto else [(w * .22, cy - 190, .62, "#7A1F2B", REMERA), (w * .78, cy - 180, .64, "#17171A", BUZO), (w * .5, cy + 120, 1.02, frente, REMERA)]
    for i, (x, y, s, color, forma) in enumerate(prendas):
        e = next(estampas)
        if solo not in (None, i):
            continue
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
        alto_e = int((258 if not buzo else 245) * s * esc)
        ancho = alto_e * e.width // e.height
        e = e.resize((ancho, alto_e), Image.LANCZOS)
        img.paste(e, (int(x * esc - ancho / 2), int((y - (185 if not buzo else 95) * s) * esc)), e)
    img = img.resize((w, h), Image.LANCZOS)
    dr = ImageDraw.Draw(img)
    detalle = producto or "Remeras de varios colores y buzos canguro negros"
    y = cy + 510
    for i, (texto, tam, peso) in enumerate(((cta, 60, 700), (PROPIO, 48, 700), (detalle, 36, 500), (MARCA, 34, 500))):
        if solo in (None, 3 + i):
            dr.text((w / 2, y), texto, font=letra(tam, peso), fill=tinta, anchor="ma")
        y += tam * 1.55
    return img


def placa_animada(diseno, cta, producto=None, laterales=None):
    """Las piezas de la placa para el reel: 3 prendas, 4 textos y la remera del frente en otros dos colores."""
    piezas = [placa_final(diseno, 1080, 1920, cta, producto, laterales, i) for i in range(7)]
    if not producto:
        piezas += [placa_final(diseno, 1080, 1920, cta, None, laterales, 2, color) for color in ("#1F3A5F", "#7A1F2B")]
    return [animacion.superficie(x) for x in piezas]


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


def pedir_cloudflare(voz, _, texto):
    """Audio MP3 de Cloudflare Workers AI (cupo gratuito diario propio)."""
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/@cf/deepgram/aura-2-es",
                      headers={"Authorization": f"Bearer {os.environ['CF_API_TOKEN']}"}, json={"text": texto, "speaker": voz}, timeout=120)
    if not r.ok:
        raise SystemExit(f"Cloudflare {r.status_code}: {r.text[:300]}")
    return r.content


@functools.cache
def kokoro():
    from kokoro_onnx import Kokoro
    carpeta = Path(tempfile.gettempdir()) / "kokoro"
    carpeta.mkdir(exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        if not (carpeta / f).exists():
            subprocess.run(["curl", "-sfL", "--retry", "5", "-o", carpeta / f"{f}.parte", f"https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/{f}"], check=True)
            (carpeta / f"{f}.parte").rename(carpeta / f)
    return Kokoro(str(carpeta / "kokoro-v1.0.onnx"), str(carpeta / "voices-v1.0.bin"))


def pedir_kokoro(voz, tono, texto):
    """Voz que corre en el mismo servidor: no tiene cupo. Más simple que las otras, por eso va última."""
    x, hz = kokoro().create(texto, voice=voz, speed=.95 / tono, lang="es-419")
    wav = io.BytesIO()
    soundfile.write(wav, np.interp(np.arange(0, len(x) - 1, tono), np.arange(len(x)), x), hz, format="WAV")  # cambia el tono; la velocidad ya está compensada
    return wav.getvalue()


def grabar(pedir, voz, estilo, texto):
    f = VOCES / (hashlib.sha1(f"{voz}|{estilo}|{texto}".encode()).hexdigest()[:16] + ".ogg")
    if not f.exists():
        x, hz = soundfile.read(io.BytesIO(pedir(voz, estilo, texto)))
        suena = np.flatnonzero(np.abs(x) > .02)
        if not len(suena):
            raise SystemExit(f"Audio mudo para: {texto}")
        soundfile.write(f, x[max(0, suena[0] - hz // 20):suena[-1] + hz // 8], hz, format="OGG", subtype="VORBIS")
    return f, *soundfile.read(f)


def locutar(frases):
    """[((voz, matiz), texto)] -> [(archivo, muestras, hz)], sin los silencios de las puntas. Si un servicio falla o se queda sin cupo,
    todo el corto pasa al siguiente, para no mezclar voces."""
    VOCES.mkdir(exist_ok=True)
    quienes = list(dict.fromkeys(voz for (voz, _), _ in frases if voz != NARRADORA[0]))  # personaje 1 y personaje 2
    mujer = [v in MUJERES for v in quienes]
    igual = len(set(mujer)) == 1
    nube, local = {NARRADORA[0]: "selena"}, {NARRADORA[0]: ("ef_dora", 1.0)}
    for v, m, el, ella, tono in zip(quienes, mujer, ("aquila", "javier"), ("estrella", "celeste"), (.95, 1.07)):
        nube[v] = ella if m else el
        local[v] = ("ef_dora" if m else "em_alex", tono if igual else 1.05 if m else 1)
    servicios = {
        "gemini": (pedir_voz, [(voz, ", ".join(filter(None, (TONO_VOZ, matiz)))) for (voz, matiz), _ in frases]),
        "cloudflare": (pedir_cloudflare, [(nube[voz], "aura-2-es") for (voz, _), _ in frases]),
        "kokoro": (pedir_kokoro, [local[voz] for (voz, _), _ in frases]),
    }
    for nombre in [os.environ["VOZ"]] if os.environ.get("VOZ") else servicios:
        pedir, voces = servicios[nombre]
        try:
            audio = [grabar(pedir, *voz, texto) for voz, (_, texto) in zip(voces, frases)]
            print(f"Voces de {nombre}.")
            return audio
        except (Exception, SystemExit) as e:
            print(f"::warning::Sin voces de {nombre}: {e!r}")
    raise SystemExit("Ningún servicio pudo generar las voces. No se publica nada.")


def boca(x, hz, inicio):
    """Apertura de la boca (0 a 1) en cada momento, según el volumen de la voz, suavizada para que no tiemble."""
    k = hz // 100
    e = np.sqrt((x[:len(x) // k * k].reshape(-1, k) ** 2).mean(1))
    e = np.clip(e / np.percentile(e, 92), 0, 1)
    curva = np.hanning(15)
    e = np.convolve(np.pad(e, 10), curva / curva.sum(), "same")
    return lambda t: float(np.interp((t - inicio) * 100 + 10, np.arange(len(e)), e, 0, 0))


LIBROS = {"Mt": "Evangelio de San Mateo", "Mc": "Evangelio de San Marcos", "Lc": "Evangelio de San Lucas", "Jn": "Evangelio de San Juan", "Hch": "Hechos de los Apóstoles"}


def leer_cita(cita):
    """«Lc 1, 26-38» -> como se dice en voz alta."""
    partes = []
    for c in cita.split("; "):
        libro, capitulo, versiculos = c.replace(",", "").split()
        partes.append(f"{LIBROS[libro]}, capítulo {capitulo}, versículo{'s' if '-' in versiculos else ''} {versiculos.replace('-', ' al ')}")
    return ". ".join(partes) + "."


def guion(historia, escena, cta):
    """Una fila por toma: ((voz, matiz), lo que se oye) o None, texto en pantalla, tamaño y si va arriba."""
    titulo, (inicio, nudo, desenlace), p1, f1, p2, f2, cierre = historia
    (v1, m1), (v2, m2) = PERSONAJES[p1], PERSONAJES[p2]
    a1, a2 = ANIMO[escena["pose"]], ANIMO[escena["final"]]
    adelanto, lazo1, lazo2 = TENSION[titulo]
    nudo, desenlace = f"{nudo} {lazo1}", f"{lazo2} {desenlace}"
    cita = CITAS.get(titulo)
    return [((NARRADORA, GANCHOS[titulo]), GANCHOS[titulo], 92, True),
            ((NARRADORA, adelanto), adelanto, 60, False),
            ((NARRADORA, inicio), inicio, 60, False),
            ((NARRADORA, nudo), nudo, 60, False),
            (((v1, f"{m1}, {a1}".strip(", ")), f1), f1, 68, False),
            (((v2, f"{m2}, {a2}".strip(", ")), f2), f2, 68, False),
            ((NARRADORA, desenlace), desenlace, 60, False),
            ((NARRADORA, f"{cierre} {leer_cita(cita.split('; ')[0])}" if cita else cierre), f"{cierre}\n({cita})" if cita else cierre, 68, False),
            (None, None if escena["producto"] else escena["grupo"], 88, True),
            ((NARRADORA, f"{cta}. {PROPIO}."), None, 0, False)]


def armar_reel(tomas, escena, filas, musica, destino):
    """`tomas(escena, bocas)` devuelve un dibujo por fila del guion."""
    with tempfile.TemporaryDirectory() as tmp:
        mudo = Path(tmp) / "mudo.mp4"
        con_voz = [i for i, f in enumerate(filas) if f[0]]
        audio = dict(zip(con_voz, locutar([filas[i][0] for i in con_voz])))
        largo = {i: len(x) / hz for i, (_, x, hz) in audio.items()}
        espera = {i: .35 if i else .1 for i in con_voz}  # silencio antes de cada frase: corto, para no perder ritmo
        dur = [max(1.8, largo[i] + espera[i] + (1.2 if i == len(filas) - 1 else .45)) if i in largo else 2 for i in range(len(filas))]
        capas = [None if not f[1] else subtitulos(*audio[i][1:], f[0][1], f[1], espera[i], f[3]) if i in audio
                 else [(.15, animacion.superficie(capa_texto(f[1], 1080, 1920, *f[2:])), 0)] for i, f in enumerate(filas)]
        bocas = [boca(audio[i][1], audio[i][2], espera[i]) if i in audio else None for i in range(len(filas))]
        st = animacion.video(escena, tomas(escena, bocas), capas, dur, mudo)
        arranca = [st[i] + espera[i] for i in con_voz]
        assert all(a + largo[i] < b for a, i, b in zip(arranca, con_voz, arranca[1:])), "hay voces superpuestas"
        total, n = st[-1] + dur[-1], len(con_voz)
        filtros = [f"[{i + 1}:a]aresample=48000,highpass=f=70,loudnorm=I=-16:TP=-2:LRA=9,aresample=48000,adelay={int(a * 1000)}:all=1[s{i}]" for i, a in enumerate(arranca)]
        filtros.append(f"[{n + 1}:a]aresample=48000,loudnorm=I=-30,aresample=48000,afade=t=in:d=1,afade=t=out:st={total - 1.5:.2f}:d=1.5[m]")
        filtros.append(f"[m]{''.join(f'[s{i}]' for i in range(n))}amix=inputs={n + 1}:duration=first:normalize=0,alimiter=limit=0.95,aformat=channel_layouts=stereo[a]")
        ffmpeg("-i", mudo, *[x for w, _, _ in audio.values() for x in ("-i", w)], "-stream_loop", -1, "-i", musica, "-filter_complex", ";".join(filtros),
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


def publicar(tipo, archivos, texto, prueba=False, portada=None):
    """`prueba`: reel de prueba, que primero ven quienes no siguen la cuenta; la dueña lo comparte con todos desde la app."""
    extra = {"trial_params": json.dumps({"graduation_strategy": "MANUAL"})} if prueba and tipo == "reel" else {}
    if portada:
        extra["cover_url"] = portada
    if tipo == "carrusel":
        hijos = [ig("POST", f"{CUENTA_IG}/media", image_url=u, is_carousel_item="true")["id"] for u in subir_fotos(archivos)]
        for h in hijos:
            esperar(h)
        cont = ig("POST", f"{CUENTA_IG}/media", media_type="CAROUSEL", children=",".join(hijos), caption=texto, is_ai_generated="true")["id"]
    else:
        video = archivos[0].read_bytes()
        for intento in range(3):  # la subida a veces falla del lado de Instagram; cada intento usa un contenedor nuevo y nada se publica hasta el final
            cont = ig("POST", f"{CUENTA_IG}/media", media_type="REELS", upload_type="resumable", caption=texto, is_ai_generated="true", **extra)["id"]
            r = requests.post(f"https://rupload.facebook.com/ig-api-upload/{GRAPH.rsplit('/', 1)[1]}/{cont}", data=video, timeout=300,
                              headers={"Authorization": f"OAuth {os.environ['IG_TOKEN']}", "offset": "0", "file_size": str(len(video))})
            if r.ok:
                break
            print(f"::warning::Instagram {r.status_code} al subir el video ({len(video) >> 20} MB): {r.text[:300]}")
            time.sleep(30)
        else:
            raise SystemExit("Instagram no aceptó el video después de 3 intentos.")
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
    cta, laterales = fiesta.get("cierre", CIERRE), [todos[0], todos[2]] if len(todos) > 2 else None
    placa = placa_final(diseno, 1080, alto, cta, producto, laterales)
    lugar, cielo, quien, pose, objeto, final = ESCENAS[historia[0]]
    escena = {"set": animacion.Set(lugar, cielo), "set_grupo": animacion.Set(lugar if fiesta else "iglesia", cielo), "p1": historia[2], "p2": historia[4],
              "quien": quien, "pose": pose, "objeto": objeto, "final": final, "producto": bool(producto), "placa": placa_animada(diseno, cta, producto, laterales) if alto == 1920 else None, "para_placa": (diseno, cta, producto, laterales),
              "estampas": [animacion.superficie(x.resize((480, 480 * x.height // x.width), Image.LANCZOS)) for x in todos],
              "grupo": PERSONALIZADOS[historia[0]][0] if propio else "Para todo tu grupo",
              "fuegos": tiempo == "anio-nuevo" or historia[0] == "Cada una con su nombre", "confeti": tiempo in ("carnaval", "egresados")}
    relato = " ".join(historia[1])
    nombres = [next((n for n in NOMBRES_PROPIOS.get(q, ()) if n in relato), q) for q in (historia[2], historia[4])]
    escena["rotulos"] = [rotulo(n) for n in nombres]
    escena["papel"] = False
    escena["datos3d"] = motor3d.datos(escena, nombres, todos, REMERA, BUZO, diseno if producto else None)
    escena["textos3d"] = [animacion.superficie(placa_final(diseno, 1080, 1920, cta, producto, laterales, i, tinta="#FFF7E6")) for i in range(3, 7)]
    if lugar == "barca":
        escena["set_final"] = animacion.Set("lago", cielo)
    return historia, escena, placa


def animo_musica(tiempo, titulo):
    """Carpeta de musica/: lo religioso y los abrazos van con música emotiva; lo patrio, con folklore; el resto, alegre."""
    if tiempo in FOLKLORE or titulo in FOLKLORE:
        return "folklore"
    return "emotiva" if tiempo not in FESTIVIDADES or tiempo in RELIGIOSAS or ESCENAS[titulo][-1] == "abrazo" else "alegre"


def generar(d, tiempo, k):
    SALIDA.mkdir(exist_ok=True)
    destino = SALIDA / "reel.mp4"
    if tiempo == "paracaidas":  # corto especial, con sus propias escenas
        disenos = [Image.open(f).convert("RGBA") for f in sorted((RAIZ / "disenos/paracaidas").glob("*.png"))]
        cta = "Pedí la tuya en la bio"
        escena = paracaidas.escena(placa_animada(disenos[0], cta, None, disenos[1:3]), [animacion.superficie(x) for x in disenos])
        filas = [((NARRADORA if q == "N" else PERSONAJES[q], t), t, tam, arriba) for q, t, tam, arriba in paracaidas.GUION]
        armar_reel(paracaidas.tomas, escena, [*filas, ((NARRADORA, f"{cta}. {PROPIO}."), None, 0, False)], RAIZ / "musica/alegre/funk.m4a", destino)
        return "reel", [destino], f"{paracaidas.EPIGRAFE}\n\n🔗 {cta}. {PROPIO}: escribinos por WhatsApp al +{WHATSAPP}\n\nHistoria de ficción. Animación y voces hechas con herramientas de IA.\n\n{paracaidas.HASHTAGS} #TownEstiloUrbano"
    tipo = formato(tiempo, k)
    historia, escena, _ = preparar(tiempo, k, 1920 if tipo == "reel" else 1350)
    texto = epigrafe(d, tiempo, historia)
    (SALIDA / "epigrafe.txt").write_text(texto, encoding="utf-8")
    filas = guion(historia, escena, FESTIVIDADES.get(tiempo, {}).get("cierre", CIERRE))
    musicas = sorted((RAIZ / "musica" / animo_musica(tiempo, historia[0])).glob("*.*"))
    try:
        with motor3d.Motor(escena["datos3d"], *((720, 1280, 2) if tipo == "reel" else (1080, 1920))) as motor:
            tomas = functools.partial(motor3d.tomas, motor)
            if tipo == "reel":
                armar_reel(tomas, escena, filas, musicas[k % len(musicas)], destino)
                return tipo, [destino], texto
            return tipo, carrusel(tomas, escena, filas), texto
    except Exception as e:  # si Chrome falla, el día sale igual con los dibujos planos
        print(f"::warning::Sin 3D: {e!r}")
    escena["papel"] = True
    escena.pop("precalcular", None)
    if tipo == "reel":
        armar_reel(animacion.tomas, escena, filas, musicas[k % len(musicas)], destino)
        return tipo, [destino], texto
    escena["placa"] = placa_animada(*escena["para_placa"])
    return tipo, carrusel(animacion.tomas, escena, filas), texto


def carrusel(tomas, escena, filas):
    laminas = [f.crop((0, 330, 1080, 1680)) for f in animacion.fotos(escena, tomas)]
    if escena["producto"]:
        laminas.pop(-2)  # sin grupo, la foto del producto ya está en la última
    archivos = []
    for i, lamina in enumerate(laminas):
        if i < len(filas) and filas[i][1]:
            capa = capa_texto(filas[i][1], 1080, 1350, round(filas[i][2] * .92), filas[i][3])
            lamina.paste(capa, mask=capa)
        archivos.append(SALIDA / f"{i + 1}.jpg")
        lamina.save(archivos[-1], quality=92)
    return archivos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", type=date.fromisoformat)
    ap.add_argument("--calendario", action="store_true")
    ap.add_argument("--campania", choices=[t for t, f in FESTIVIDADES.items() if f.get("manual")] + ["paracaidas"], help="campaña manual")
    ap.add_argument("--publicar", action="store_true", help="con --campania: publica ahora")
    ap.add_argument("--prueba", action="store_true", help="reel de prueba; si la cuenta no puede, sale como reel común")
    ap.add_argument("--turno", type=int, help="con --campania personalizado: historia extra, aparte de la del día")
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
        agenda[d] = (a.campania, 0 if a.campania != "personalizado" else turno_personalizado(d) if a.turno is None else a.turno)
    if d not in agenda:
        print(f"{d}: no toca publicar.")
        return
    real = os.environ.get("PUBLICAR") == "true" and not a.fecha and (a.publicar or not a.campania)
    tiempo, k = agenda[d]
    registro = tiempo if a.turno is None else f"extra-{a.turno}"
    if real and any((f["fecha"], f["tiempo"]) == (str(d), registro) for f in csv.DictReader(REGISTRO.open(encoding="utf-8"))):
        print(f"{d}: ya se publicó.")
        return
    tipo, archivos, texto = generar(d, tiempo, k)
    print(f"{d}: {tipo} de {tiempo} generado.")
    if real:
        try:
            media = publicar(tipo, archivos, texto, a.prueba)
        except SystemExit as e:
            if not a.prueba:
                raise
            print(f"::warning::No se pudo como reel de prueba, va como reel común: {e}")
            media = publicar(tipo, archivos, texto)
        with REGISTRO.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([d, registro, tipo, media])
        print(f"Publicado: {media}")


if __name__ == "__main__":
    main()
