"""Reel diario "ese amigo que…": dibujo plano por código (gratis, sin cupo), con la remera del último carrusel fandom como remate.

    python amigo.py [--tema gatos] [--publicar]
"""
import argparse
import csv
import io
import json
import math
import random
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import cairocffi as C
import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import cine
import fandom
import publicar

W, H, FPS = 1080, 1920, 60
TINTA = "#16213A"
ESTAMPAS = "https://github.com/TomasGervasoni/estampas-liturgicas/releases/download/estampas-fandom"
VOZ = ("Zubenelgenubi", "amigo contando una anécdota, rápido, canchero y divertido")
# tema: lugar, cuatro frases (lo que se dice, cartel, globo, dibujo en inglés) y el remate. Las otras cuatro salen de COMUNES. {0} va siempre primero: es el gancho.
GUIONES = {
    "gatos": ("living", [("Todos tenemos un amigo que le pide permiso al gato para sentarse.", "EL ESCLAVO DEL MICHI", "¿Puedo?", "a smug orange cat sitting on an armchair like a king"), ("Tiene tres mil fotos en el celular. Dos mil novecientas son del gato.", "2.900 FOTOS", "Mirá esta", "a smartphone showing a cat photo"), ("Si el gato se duerme encima, no sale de su casa.", "HOY NO SALE", "Shhh", "a fat cat sleeping curled up"), ("Le festejó el cumpleaños. Con torta. Y nos hizo cantar.", "NOS HIZO CANTAR", "¡Miau cumple!", "a birthday cake with a cat figure on top")], ("El gato todavía no opinó.", "CERO ESTRELLAS")),
    "perros": ("calle", [("Todos tenemos un amigo que saluda primero al perro y después a vos.", "VOS, SEGUNDO", "¡Hola, bebé!", "a happy caramel mixed breed dog wagging its tail"), ("Salió a comprar pan. Volvió con otro perro.", "ME SIGUIÓ", "Me eligió", "a paper bag of bread with a puppy inside"), ("Conoce a todos los perros del barrio. De los dueños, ni un nombre.", "EL PAPÁ DE FIRULAIS", "¿Usted era…?", "a dog leash and a round dog tag"), ("Pide el asado con hueso. Él ni lo prueba.", "ES PARA EL GORDO", "Con hueso", "a big juicy bone on a plate")], ("El perro ya tiene la suya. En talle chico.", "CON MODELO INCLUIDO")),
    "terror": ("noche", [("Todos tenemos un amigo que se ríe en las películas de terror.", "EL QUE NO TIENE MIEDO", "Ja, ja", "a movie ticket and a ghost"), ("Mientras vos te tapás los ojos, él come pochoclo.", "TRANQUILÍSIMO", "Ñam", "a big popcorn bucket"), ("Te dice «mirá, ahora aparece». Y aparece.", "TE LO DIJE", "¡Ahí!", "a clapperboard with a tiny monster hand"), ("Pero si se corta la luz, es el primero en gritar.", "SE CORTÓ LA LUZ", "¡MAMÁ!", "a candle melting in the dark")], ("Ahora duerme con la remera. Y con la luz prendida.", "POR LAS DUDAS")),
    "mechas": ("living", [("Todos tenemos un amigo que habla de robots gigantes en cualquier cena.", "OTRA VEZ LOS ROBOTS", "Unidad 07…", "a small toy robot with a sword"), ("Vos preguntás cómo anda y te cuenta una batalla.", "PREGUNTASTE MAL", "¡Pium!", "a dinner plate with a tiny robot on it"), ("Tiene un muñeco en una vitrina. No se toca. No se respira cerca.", "NO TOCAR", "¡Ojo!", "a glass display cabinet with a robot figure"), ("Lloró por un robot. Dos veces. En público.", "LLORÓ POR UN ROBOT", "Snif", "a box of tissues with a broken toy robot")], ("La vitrina sigue sin tocarse.", "NI RESPIRAR")),
    "kaijus": ("calle", [("Todos tenemos un amigo que ve una lagartija y grita: ¡un monstruo gigante!", "MIDE 4 CENTÍMETROS", "¡Corran!", "a tiny green lizard"), ("En la playa no hace castillos. Hace ciudades, para pisarlas.", "ADIÓS, CIUDAD", "¡Grrr!", "a sand castle city being crushed by a foot"), ("Vio la misma película cuarenta veces y se sorprende igual.", "VEZ NÚMERO 40", "¡Noo!", "an old television with a giant monster"), ("Una vez aplaudió al monstruo. Nosotros íbamos por los buenos.", "EQUIPO EQUIVOCADO", "¡Bravo!", "a cute giant monster bowing with flowers")], ("Y nadie más pisó un castillo.", "POR AHORA")),
    "gamer": ("living", [("Todos tenemos un amigo que dice «una más y me duermo».", "MENTIRA", "La última", "a generic game controller on fire"), ("Eran las once. Ahora son las cinco.", "05:00 AM", "Otra más", "an alarm clock with tired eyes"), ("Pierde y la culpa es del control, del internet o del vecino.", "NUNCA ES ÉL", "¡Lag!", "a broken game controller"), ("La madre le habla y contesta: no puedo pausar, es online.", "NO SE PAUSA", "¡Ma!", "a wifi router smoking")], ("Llegó tarde igual. Pero con estilo.", "LOGRO DESBLOQUEADO")),
    "metal": ("boliche", [("Todos tenemos un amigo que escucha metal hasta para lavar los platos.", "LAVA CON DOBLE BOMBO", "¡RAAAH!", "a kitchen sponge doing the horns hand sign with soap bubbles"), ("Va de negro a la playa. Con cuarenta grados.", "40 GRADOS", "Estoy bien", "a sun sweating wearing sunglasses"), ("Parece malísimo. Llora con los videos de perritos.", "SECRETO REVELADO", "Aww", "a cute puppy with a bow"), ("En el casamiento pidió un tema. Se fueron las tías.", "CHAU, TÍAS", "¡Más fuerte!", "a wedding cake with an electric guitar on top")], ("Y las tías pidieron talle.", "TÍAS METALERAS")),
    "brujas": ("noche", [("Todos tenemos una amiga que te culpa de todo por tu signo.", "TÍPICO DE GÉMINIS", "Ajá…", "a crystal ball with purple smoke"), ("Le contás un problema y saca las cartas.", "SALIÓ LA LUNA", "Uy", "three tarot cards with a moon"), ("No firma nada si Mercurio está retrógrado.", "MERCURIO, OTRA VEZ", "Hoy no", "a spinning planet with an angry face"), ("Dijo que tu ex iba a escribir. Escribió esa noche.", "CÓMO SABÍA", "Te dije", "a smartphone with a heart message")], ("Dice que ya lo había visto venir.", "OBVIO")),
    "fantasia": ("living", [("Todos tenemos un amigo que tira un dado para decidir qué comer.", "SACÓ UN 3", "Ensalada", "a twenty sided die next to a hamburger"), ("La partida era de dos horas. Van ocho años.", "SESIÓN 412", "Sigamos", "a treasure map and dice"), ("Hace una voz distinta para cada personaje. Son veintiséis.", "26 VOCES", "¡Alto ahí!", "a theater mask with an elf ear"), ("Se murió su personaje y pidió el día en el trabajo.", "DÍA DE DUELO", "Era elfo", "a small tombstone with flowers")], ("Tiró el dado: sacó un veinte.", "ÉXITO CRÍTICO")),
    "espacio": ("noche", [("Todos tenemos un amigo que frena un asado para mostrarte un planeta.", "ES UNA LUCECITA", "¡Saturno!", "a ringed planet"), ("Vos ves un punto. Él te da una clase de una hora.", "HORA Y MEDIA", "Y además…", "a telescope"), ("Te despierta a las cuatro por una lluvia de estrellas.", "04:00 AM", "¡Dale!", "an alarm clock with shooting stars"), ("Estaba nublado.", "NUBLADO", "Uh", "a sad grey cloud")], ("Y el asado, carbón.", "EN ÓRBITA")),
    "dinos": ("calle", [("Todos tenemos un amigo adulto que te corrige el nombre de un dinosaurio.", "TIENE 34 AÑOS", "En realidad…", "a cute green dinosaur with glasses"), ("En el museo corre más que los nenes.", "PERMISO, NENE", "¡Ahí está!", "a dinosaur skeleton"), ("Sabe cuánto pesaba cada uno. No sabe cuánto debe de luz.", "PRIORIDADES", "7 toneladas", "an electricity bill with a crying face"), ("Le regalaron un libro para chicos de seis. Lloró.", "EL MEJOR REGALO", "Gracias", "a childrens book with a dinosaur")], ("Los nenes ahora le piden autógrafos.", "ESTRELLA DEL MUSEO")),
    "cyber": ("boliche", [("Todos tenemos un amigo que vive en el año dos mil setenta y siete.", "SU PIEZA TIENE 14 LEDS", "Bienvenido", "a purple neon led strip lamp"), ("Le habla a la heladera. La heladera no es inteligente.", "ES UNA HELADERA", "Abrite", "a fridge with a grumpy face"), ("Usa lentes oscuros de noche. Se llevó puesto un poste.", "AUCH", "¡Pum!", "a bent street lamp with stars"), ("Dice que las máquinas van a dominar el mundo. No sabe imprimir.", "ATASCO DE PAPEL", "¿Cómo era?", "a printer with jammed paper and smoke")], ("La impresora sigue ganando.", "IMPRESORA 1, AMIGO 0")),
    "abismo": ("noche", [("Todos tenemos un amigo que en el mar pregunta: ¿y qué habrá abajo?", "NO ERA EL MOMENTO", "¿Eh?", "a scary deep sea fish with a light"), ("Vos flotando tranquilo. Él contándote de un pulpo gigante.", "GRACIAS, AMIGO", "Diez metros", "a giant octopus"), ("Mira documentales del fondo del mar para dormirse.", "RELAX", "Zzz", "an old television with a jellyfish"), ("Lo rozó un alga y salió caminando sobre el agua.", "ERA UN ALGA", "¡AAAH!", "a piece of green seaweed")], ("Al mar no vuelve. Pero facha tiene.", "DESDE LA ORILLA")),
}
COMUNES = [("Al principio lo cargábamos.", "JA JA JA", "¡Jaja!"), ("Hasta que cayó con esta remera.", "", ""), ("Y ahora todos queremos una.", "ESPERÁ, ¿DÓNDE LA COMPRASTE?", "¡Yo quiero!"), ("Etiquetá a ese amigo. Las ocho remeras están en el perfil.", "ETIQUETALO", "")]
PIELES = ["#F2B48C", "#C9855A", "#8D5637", "#E9A277"]
# ángulos de brazo y antebrazo, izquierdo y derecho: 90 cuelga, -90 apunta arriba
POSES = {"quieto": (100, 94, 80, 86), "festeja": (-128, -96, -52, -84), "caderas": (132, 42, 48, 138), "senala": (100, 94, 2, -6), "muestra": (178, 186, 80, 86), "tapa": (100, 94, 52, -112),
         "rie": (122, 24, 58, 156), "duda": (128, 196, 52, -16), "celu": (100, 94, 58, -62), "corre": (150, 60, 20, -70), "abre": (160, 215, 20, -35)}
LUGARES = {  # cielo arriba, cielo abajo, piso, piso claro
    "living": ("#F7C873", "#FBE3B0", "#C4744A", "#D58A5E"), "noche": ("#1E1B4B", "#6B4C9A", "#2D2A55", "#3B3769"), "calle": ("#45B7E8", "#CDEFF6", "#8C93A8", "#A3AABD"), "boliche": ("#3A0F4F", "#D9367C", "#2A0D3B", "#45175E")}


def rgb(h):
    return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def resorte(t, d=.0):
    """0 → 1 con rebote."""
    t = max(0, t - d)
    return 1 - math.exp(-8 * t) * math.cos(13 * t) if t else 0


class Lapiz:
    def __init__(self, c): self.c = c
    def forma(self, relleno, borde=TINTA, ancho=11):
        self.c.set_source_rgb(*rgb(relleno))
        if borde:
            self.c.fill_preserve(); self.c.set_source_rgb(*rgb(borde)); self.c.set_line_width(ancho); self.c.set_line_join(C.LINE_JOIN_ROUND); self.c.stroke()
        else:
            self.c.fill()
    def caja(self, x, y, w, h, r):
        c = self.c; c.new_sub_path()
        for cx, cy, a in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0), (x + r, y + h - r, 90), (x + r, y + r, 180)): c.arc(cx, cy, r, math.radians(a), math.radians(a + 90))
        c.close_path()
    def circulo(self, x, y, r): self.c.new_sub_path(); self.c.arc(x, y, r, 0, 2 * math.pi); self.c.close_path()
    def linea(self, pts, color, ancho):
        c = self.c; c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]
        c.set_line_cap(C.LINE_CAP_ROUND); c.set_line_join(C.LINE_JOIN_ROUND); c.set_line_width(ancho); c.set_source_rgb(*rgb(color)); c.stroke()
    def tubo(self, pts, color, ancho): self.linea(pts, TINTA, ancho + 20); self.linea(pts, color, ancho)
    def imagen(self, s, x, y, k=1., giro=0., alfa=1.):
        """Centrada en (x, y)."""
        if k < .01: return
        c = self.c; c.save(); c.translate(x, y); c.rotate(giro); c.scale(k, k); c.set_source_surface(s, -s.get_width() / 2, -s.get_height() / 2); c.paint_with_alpha(alfa); c.restore()


def superficie(im):
    a = np.asarray(im.convert("RGBA")).astype(np.uint16)
    b = np.dstack([a[..., 2] * a[..., 3] // 255, a[..., 1] * a[..., 3] // 255, a[..., 0] * a[..., 3] // 255, a[..., 3]]).astype(np.uint8)
    return C.ImageSurface.create_for_data(bytearray(b.tobytes()), C.FORMAT_ARGB32, im.width, im.height)


def letrero(texto, tam, relleno="#FFD23F", fuente="Bangers-Regular", caja=None, ancho=940):
    """Texto gordo con relieve, o adentro de un cartel de color."""
    f = ImageFont.truetype(str(cine.RAIZ / f"fuentes/{fuente}.ttf"), tam)
    lineas = [""]
    for p in texto.split():
        junto = f"{lineas[-1]} {p}".strip()
        if f.getlength(junto) <= ancho or not lineas[-1]: lineas[-1] = junto
        else: lineas.append(p)
    paso, w = int(tam * 1.06), int(max(map(f.getlength, lineas)))
    im = Image.new("RGBA", (w + 110, paso * len(lineas) + 90))
    d = ImageDraw.Draw(im)
    if caja:
        d.rounded_rectangle((8, 16, im.width - 8, im.height - 6), 26, fill=TINTA)
        d.rounded_rectangle((8, 6, im.width - 8, im.height - 20), 26, fill=caja, outline=TINTA, width=9)
    for i, l in enumerate(lineas):
        p = (im.width / 2, 34 + i * paso)
        if not caja:
            for k in range(16, 0, -2): d.text((p[0] + k * .5, p[1] + k), l, font=f, fill=TINTA, anchor="ma", stroke_width=10, stroke_fill=TINTA)
        d.text(p, l, font=f, fill=relleno, anchor="ma", stroke_width=0 if caja else 9, stroke_fill=TINTA)
    return superficie(im)


def persona(g, x, y, s, p, pose, cara, t, giro=0.):
    """p: piel, pelo, color_pelo, remera, pantalon, estampa (superficie o None), signo. pose: cuatro ángulos."""
    c = g.c
    c.save(); c.translate(x, y); c.scale(s, s)
    c.save(); c.scale(1, .16); g.circulo(0, 30, 150); c.set_source_rgba(0, 0, 0, .22); c.fill(); c.restore()
    respira = 4 * math.sin(t * 3 + p["fase"])
    for lado in (-1, 1):
        g.tubo([(lado * 46, -330), (lado * 50, -30)], p["pantalon"], 62)
        g.caja(lado * 58 - 52, -44, 104, 46, 22); g.forma("#FFFFFF")
    c.translate(0, respira); c.rotate(giro)
    # torso
    c.move_to(-112, -640); c.curve_to(-60, -668, 60, -668, 112, -640); c.line_to(122, -318); c.curve_to(60, -300, -60, -300, -122, -318); c.close_path(); g.forma(p["remera"])
    if p.get("estampa"):
        e = p["estampa"]; k = min(176 / e.get_width(), 250 / e.get_height())
        g.imagen(e, 0, -484, k)
    elif p.get("signo"):
        g.imagen(p["signo"], 0, -480, .8 + .06 * math.sin(t * 6))
    # brazos
    for lado, (a, b) in zip((-1, 1), (pose[:2], pose[2:])):
        h = (lado * 118, -606); a, b = math.radians(a), math.radians(b)
        cod = (h[0] + 128 * math.cos(a), h[1] + 128 * math.sin(a)); man = (cod[0] + 128 * math.cos(b), cod[1] + 128 * math.sin(b))
        g.tubo([h, cod, man], p["piel"], 42)
        manga = (h[0] + 82 * math.cos(a), h[1] + 82 * math.sin(a))
        g.linea([h, manga], TINTA, 88); g.linea([h, manga], p["remera"], 66)
    # cabeza
    c.translate(0, -655); c.rotate(.035 * math.sin(t * 2.3 + p["fase"]) + {"triste": .1, "risa": -.08}.get(cara, 0))
    g.tubo([(0, 6), (0, -30)], p["piel"], 50)
    pelo = p["color_pelo"]
    if p["pelo"] == "largo":
        for x in (-122, 60): g.caja(x, -190, 62, 226, 30); g.forma(pelo)  # dos mechones a los costados, sin tapar cuello ni mentón
    if p["pelo"] == "rodete": g.circulo(0, -262, 48); g.forma(pelo)
    for lado in (-1, 1): g.circulo(lado * 94, -112, 20); g.forma(p["piel"])
    g.caja(-94, -216, 188, 204, 78); g.forma(p["piel"])
    if p["pelo"] == "gorra":
        c.move_to(-100, -150); c.curve_to(-104, -262, 104, -262, 100, -150); c.close_path(); g.forma(pelo); g.caja(40, -170, 122, 30, 15); g.forma(pelo)
    elif p["pelo"] == "rulos":
        for i in range(7): a = math.pi + math.pi * i / 6; g.circulo(88 * math.cos(a), -168 + 62 * math.sin(a), 42); g.forma(pelo)
        g.caja(-86, -212, 172, 56, 26); g.forma(pelo, None)
    elif p["pelo"] == "punta":
        c.move_to(-100, -150); [c.line_to(*q) for q in ((-112, -250), (-66, -222), (-44, -290), (-6, -232), (34, -296), (54, -226), (110, -256), (100, -150))]; c.curve_to(60, -186, -60, -186, -100, -150); c.close_path(); g.forma(pelo)
    else:
        c.move_to(-98, -126); c.curve_to(-118, -262, 118, -262, 98, -126); c.curve_to(76, -184, -30, -190, -98, -126); c.close_path(); g.forma(pelo)
    if p.get("barba"):
        c.move_to(-92, -96); c.curve_to(-92, 18, 92, 18, 92, -96); c.curve_to(56, -58, -56, -58, -92, -96); c.close_path(); g.forma(pelo)
    cierra = (t * .37 + p["fase"]) % 1 > .965
    for lado in (-1, 1):
        ex = lado * 38
        if cara == "risa" or cierra: g.linea([(ex - 16, -108), (ex, -122 if cara == "risa" else -108), (ex + 16, -108)], TINTA, 9)
        elif cara == "sorpresa": g.circulo(ex, -114, 25); g.forma("#FFFFFF", TINTA, 8); g.circulo(ex, -112, 9); g.forma(TINTA, None)
        else: g.circulo(ex, -110, 13); g.forma(TINTA, None); g.circulo(ex + 4, -114, 4); g.forma("#FFFFFF", None)
        alto, inc = {"serio": (-140, -6), "sorpresa": (-158, 0), "triste": (-144, 9), "risa": (-146, 0), "pillo": (-142 - 10 * (lado > 0), -7)}.get(cara, (-144, 0))
        g.linea([(ex - 20, alto - lado * inc), (ex + 20, alto + lado * inc)], TINTA, 9)
    if p.get("lentes"):
        for lado in (-1, 1): g.caja(lado * 41 - 36, -138, 72, 50, 16); g.forma("#FF8A1E" if cara == "pillo" else "#20263C", TINTA, 9)
        g.linea([(-6, -116), (6, -116)], TINTA, 9)
    y0 = -62
    if cara == "risa": c.move_to(-40, y0 - 6); c.curve_to(-34, y0 + 44, 34, y0 + 44, 40, y0 - 6); c.close_path(); g.forma("#7A1F2B", TINTA, 8); g.caja(-27, y0 - 3, 54, 12, 5); g.forma("#FFFFFF", None)
    elif cara == "sorpresa": c.save(); c.translate(0, y0 + 8); c.scale(.8, 1); g.circulo(0, 0, 21); c.restore(); g.forma("#7A1F2B", TINTA, 8)
    else:
        q = {"triste": -20, "serio": 0, "pillo": 16}.get(cara, 20); c.move_to(-30, y0 + (4 if q >= 0 else 14)); c.curve_to(-14, y0 + q, 14, y0 + q, 30, y0 + (4 if q >= 0 else 14) - 10 * (cara == "pillo"))
        c.set_line_cap(C.LINE_CAP_ROUND); c.set_line_width(9); c.set_source_rgb(*rgb(TINTA)); c.stroke()
    c.restore()


def fondo(g, lugar, t, rayos):
    c = g.c
    a, b, piso, claro = LUGARES[lugar]
    d = C.LinearGradient(0, 0, 0, 1250); d.add_color_stop_rgb(0, *rgb(a)); d.add_color_stop_rgb(1, *rgb(b)); c.set_source(d); c.rectangle(-300, -300, W + 600, H + 600); c.fill()
    if rayos:
        c.save(); c.translate(W / 2, 800); c.rotate(t * .25)
        for i in range(14): c.move_to(0, 0); c.arc(0, 0, 1900, i * math.pi / 7, (i + .5) * math.pi / 7); c.close_path()
        c.set_source_rgba(1, 1, 1, .26 * rayos); c.fill(); c.restore()
    if lugar == "living":
        g.caja(90, 330, 300, 300, 18); g.forma("#8FD3F0"); g.linea([(240, 335), (240, 625)], TINTA, 9); g.linea([(95, 480), (385, 480)], TINTA, 9)
        g.caja(690, 380, 250, 190, 12); g.forma("#E4577A"); g.circulo(815, 475, 52); g.forma("#FFD23F")
        g.caja(-60, 940, 1200, 330, 70); g.forma("#4C7A9E"); [(g.caja(x, 1000, 380, 200, 46), g.forma("#5E90B6")) for x in (-20, 350, 720)]
    elif lugar == "calle":
        for i in range(5): X = (i * 320 + t * 22) % 1600 - 260; Y = 330 + 70 * (i % 3); [(g.circulo(X + o, Y - e, r), g.forma("#FFFFFF", None)) for o, e, r in ((0, 0, 46), (52, 18, 58), (110, 0, 44))]
        for x, w, h, k in ((-40, 260, 700, "#F28C6A"), (210, 220, 520, "#6CB8A6"), (650, 230, 600, "#F2C14E"), (870, 280, 760, "#9A7BC4")):
            g.caja(x, 1270 - h, w, h + 40, 12); g.forma(k)
            for fy in range(int(h // 150)): [(g.caja(x + 36 + 96 * fx, 1310 - h + 60 + 130 * fy, 54, 70, 8), g.forma("#FFF1C9", TINTA, 7)) for fx in range(int((w - 40) // 96))]
    elif lugar == "noche":
        for i in range(40): r = 3 + 2 * math.sin(t * 3 + i); g.circulo((i * 277) % 1080, (i * 173) % 900, max(1, r)); g.forma("#FFFFFF", None)
        g.circulo(830, 330, 110); g.forma("#FFF1C9", None); g.circulo(790, 300, 92); g.forma("#2C2660", None)
        for x, h in ((-30, 380), (150, 300), (760, 340), (930, 420)): c.move_to(x, 1270); c.line_to(x + 110, 1270 - h); c.line_to(x + 220, 1270); c.close_path(); g.forma("#1D3B4A")
    else:
        for i in range(5):
            c.save(); c.translate(90 + 225 * i, -40); c.rotate(.35 * math.sin(t * 1.7 + i)); c.move_to(0, 0); c.line_to(-150, 1400); c.line_to(150, 1400); c.close_path(); c.set_source_rgba(*rgb(("#3DF5FF", "#FFD23F", "#FF5CD6", "#7CFF6B", "#FF8A1E")[i]), .2); c.fill(); c.restore()
        c.save(); c.translate(540, 300); g.circulo(0, 0, 96); g.forma("#D8DEEC"); [g.linea([(-94 * math.cos(k), 94 * math.sin(k)), (94 * math.cos(k), 94 * math.sin(k))], "#8C93A8", 5) for k in (-.7, -.3, 0, .3, .7)]; c.restore()
    c.rectangle(-300, 1262, W + 600, 1000); g.forma(piso, TINTA, 12)
    for i in range(9): c.save(); c.translate((i * 233) % 1100, 1370 + (i * 97) % 480); c.scale(1, .22); g.circulo(0, 0, 46); c.restore(); g.forma(claro, None)


def globo(g, s, x, y, k, lado):
    if k <= .02: return
    c = g.c; w, h = s.get_width() + 20, s.get_height() + 6
    c.save(); c.translate(x, y); c.scale(k, k)
    c.move_to(-lado * 30, h / 2 - 10); c.line_to(-lado * 70, h / 2 + 66); c.line_to(lado * 26, h / 2 - 10); c.close_path(); g.forma("#FFFFFF")
    g.caja(-w / 2, -h / 2, w, h, 44); g.forma("#FFFFFF"); c.move_to(-lado * 27, h / 2 - 14); c.line_to(-lado * 60, h / 2 + 44); c.line_to(lado * 22, h / 2 - 14); c.close_path(); g.forma("#FFFFFF", None)
    g.imagen(s, 0, 4); c.restore()


# plano: (zoom inicial, zoom final, centro x, centro y); poses y caras de (distinto, los otros); entrada
ESCENAS = [
    dict(cam=(1.04, 1.12, 540, 960), raro=("duda", "pillo"), otros=("quieto", "serio"), salta=True),
    dict(cam=(1.5, 1.62, 560, 800), raro=("celu", "risa"), otros=("quieto", "serio")),
    dict(cam=(1.02, 1.1, 540, 960), raro=("caderas", "pillo"), otros=("duda", "sorpresa"), corrido=-1),
    dict(cam=(1.32, 1.12, 540, 860), raro=("abre", "sorpresa"), otros=("tapa", "triste"), corrido=1),
    dict(cam=(1.06, 1.18, 540, 900), raro=("quieto", "triste"), otros=("rie", "risa"), senalan=True),
    dict(estampa=True),
    dict(cam=(1.14, 1.04, 540, 940), raro=("caderas", "pillo"), otros=("festeja", "sorpresa"), puesta=True, rayos=1),
    dict(cam=(1.34, 1.46, 540, 830), raro=("rie", "risa"), otros=("quieto", "feliz"), puesta=True, todos=True),
    dict(cam=(1.02, 1.1, 540, 960), raro=("festeja", "risa"), otros=("festeja", "risa"), puesta=True, todos=True, rayos=1, final=True),
]


def guion(tema, historial):
    """Nueve frases. Si el tema ya salió, Gemini escribe otras con la misma forma; si no contesta, vuelven las de siempre."""
    lugar, seis, remate = GUIONES[tema]
    vez = sum(d["tema"] == tema for d in historial) - 1
    if vez > 0:
        r = cine.mirar(f"""Escribís reels cómicos en español rioplatense: "ese amigo que…", para fans de {fandom.TEMAS[tema][0]}. Este ya salió: {json.dumps([*seis, remate], ensure_ascii=False)}
Escribí OTRO distinto con la misma forma. JSON: {{"frases": [["Todos tenemos un amigo que …", "CARTEL", "globo", "one funny object in English"], [..], [..], [..]], "remate": ["frase corta y graciosa", "CARTEL"]}}.
Situaciones cotidianas que cualquiera reconoce, cada vez más exageradas. Frases de 6 a 14 palabras, números en letras. Cartel hasta 24 letras, globo hasta 12.
Nada de marcas, sagas, bandas, famosos, clubes, política, religión, alcohol, sexo ni burlas al cuerpo.""", [])
        try:
            nuevas = [tuple(map(str, f)) for f in r["frases"]]
            assert len(nuevas) == 4 and all(len(f) == 4 and len(f[0]) < 110 and len(f[1]) <= 30 and len(f[2]) <= 16 for f in nuevas) and len(r["remate"]) == 2
            seis, remate = nuevas, tuple(r["remate"])
        except Exception as e:
            print(f"::warning::Guion de siempre: {e!r}")
    return lugar, [*seis, COMUNES[0], COMUNES[1], COMUNES[2], (*remate, ""), COMUNES[3]]


def dibujo(texto, semilla):
    """El objeto del chiste, como calcomanía con borde blanco. Si no sale, la escena va sin él."""
    try:
        im = cine.pedir_imagen(f"Flat vector cartoon sticker of {texto}, thick dark navy outlines, simple bold shapes, bright flat colors, single object centered with empty margin, isolated on a pure solid white background. No text, no letters, no logos.", [], semilla, 512, 512)
    except (Exception, SystemExit) as e:
        print(f"::warning::Sin dibujo: {e!r}"[:200])
        return None
    zona = im.copy()
    for p in ((0, 0), (511, 0), (0, 511), (511, 511)): ImageDraw.floodfill(zona, p, (255, 0, 255), thresh=60)
    alfa = Image.fromarray((np.any(np.asarray(zona) != (255, 0, 255), 2) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3))
    borde = alfa.filter(ImageFilter.MaxFilter(19)).filter(ImageFilter.GaussianBlur(1.5))
    salida = Image.new("RGBA", im.size, "white"); salida.putalpha(borde); salida.paste(im, mask=alfa)
    return superficie(salida)


def traer_estampa(dia, n=1):
    r = requests.get(f"{ESTAMPAS}/estampa-{dia['fecha']}-{dia['tema']}-{n}.jpg", timeout=60)
    r.raise_for_status()
    return Image.open(io.BytesIO(r.content)).convert("RGB")


def armar(tema, frases, lugar, arte, negra, semilla, destino):
    azar = random.Random(semilla)
    audio = [(None, cine.apurar(v, x, hz, f[0], 17), hz) for f, (v, x, hz) in zip(frases, publicar.locutar([(VOZ, f[0]) for f in frases]))]
    objetos = [dibujo(f[3], azar.randrange(10**6)) if len(f) > 3 else None for f in frases]
    linea, reloj = [], 0.
    for f, (_, x, hz) in zip(frases, audio):
        seg = round((len(x) / hz + (.18 if len(linea) < 8 else 1.3)) * FPS) / FPS  # casi sin aire entre frases: cada una trae un plano nuevo
        linea.append((reloj, seg, f, x, hz)); reloj += seg
    arte = arte.copy(); arte.thumbnail((900, 1200))
    a = np.asarray(arte).astype(np.int16)  # el fondo de la estampa se vuelve transparente
    alfa = np.clip((a.max(2) if negra else 255 - a.min(2)) * 3 - 30, 0, 255).astype(np.uint8)
    estampa = superficie(Image.fromarray(np.dstack([a.astype(np.uint8), alfa]), "RGBA"))
    tela, lisa = "#1B1D26" if negra else "#FFFFFF", "#8FA3B8"
    signo = letrero("?", 190)
    pelos = azar.sample(["corto", "rulos", "gorra", "largo", "rodete"], 3)
    pieles = azar.sample(PIELES, 3)
    def gente(i, **k): return dict(piel=pieles[i], pelo=pelos[i], color_pelo=azar.choice(["#2B1B17", "#5A3420", "#1D1D28"]) if pelos[i] != "gorra" else azar.choice(["#12A594", "#E4573D"]), pantalon="#3E5C86", remera=lisa, fase=i * 1.7, **k)
    raro = dict(gente(0), pelo="punta" if tema in ("metal", "cyber", "gamer") else "rulos", color_pelo="#6B3A22", pantalon="#2A2F45", lentes=tema in ("cyber", "gamer", "terror", "espacio"), barba=tema in ("metal", "fantasia"))
    if tema == "brujas": raro.update(pelo="largo", color_pelo="#4B2A63")
    otros = [gente(1), gente(2)]
    if otros[0]["pelo"] == raro["pelo"]: otros[0]["pelo"] = "corto"
    if otros[1]["pelo"] == raro["pelo"]: otros[1]["pelo"] = "gorra"
    carteles = [letrero(f[1], 104, "#FFFFFF", caja=("#E4573D", "#4C5FD5", "#12A594")[i % 3], ancho=860) if f[1] else None for i, f in enumerate(frases)]
    globos = [texto_globo(f[2]) if f[2] else None for f in frases]
    subs = [publicar.subtitulos(x, hz, f[0], f[0], 0, False) for _, _, f, x, hz in linea]
    ultimo, muestras = [None], []
    papel = [(azar.uniform(0, W), azar.uniform(-900, 0), azar.uniform(500, 900), azar.uniform(0, 6), azar.choice(["#FFD23F", "#E4573D", "#12A594", "#FF5CD6", "#3DB8FF"])) for _ in range(70)]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        sale = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-maxrate", "7M", "-bufsize", "14M",
                                 "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", str(tmp / "mudo.mp4")], stdin=subprocess.PIPE)
        lienzo = C.ImageSurface(C.FORMAT_RGB24, W, H); c = C.Context(lienzo); g = Lapiz(c)
        antes = [POSES["quieto"]] * 3
        for n, (inicio, seg, f, x, hz) in enumerate(linea):
            e, total = ESCENAS[n], round(seg * FPS)
            if not e.get("estampa"):
                po = e["otros"][0]
                metas = [POSES[e["raro"][0]], POSES["senala"] if e.get("senalan") else POSES[po], POSES["muestra"] if e.get("senalan") else POSES[po]]
            for i in range(total):
                t, T = i / FPS, inicio + i / FPS
                c.identity_matrix(); c.save()
                if e.get("estampa"):  # la remera entera, que gira y crece: el momento que se guardó desde el principio
                    fondo(g, lugar, T, 1)
                    k = resorte(t); s = (.55 + .45 * k) * (1 + .03 * t)
                    c.translate(540, 800); c.rotate(.05 * math.sin(T * 2) + .5 * (1 - min(1, t * 4))); c.scale(s, s)
                    c.move_to(-160, -520); c.curve_to(-70, -440, 70, -440, 160, -520); [c.line_to(*q) for q in ((330, -455), (520, -190), (372, -88), (322, -165), (330, 560), (-330, 560), (-322, -165), (-372, -88), (-520, -190), (-330, -455))]; c.close_path(); g.forma(tela, TINTA, 16)
                    z = min(520 / estampa.get_width(), 760 / estampa.get_height()); g.imagen(estampa, 0, 40, z)
                else:
                    z0, z1, cx, cy = e["cam"]
                    u = i / total; z = z0 + (z1 - z0) * u + .1 * math.exp(-9 * t)
                    c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-W / 2 + (W / 2 - cx) * min(1, z - 1) * 2, -H / 2 + (H / 2 - cy) * min(1, z - 1) * 1.6)
                    fondo(g, lugar, T, e.get("rayos", 0))
                    k = resorte(t); poses = [tuple(p + (q - p) * k for p, q in zip(v, m)) for v, m in zip(antes, metas)]
                    puesto = {"estampa": estampa, "remera": tela}
                    corr = 60 * e.get("corrido", 0)
                    for j, (px, p) in enumerate(((250, otros[0]), (830, otros[1]))):
                        salto = -abs(math.sin(T * 7 + j)) * 46 if e["otros"][0] == "festeja" else -abs(math.sin(T * 11 + j)) * 10 if e["otros"][1] == "risa" else 0
                        ropa = puesto if e.get("todos") else {}
                        persona(g, px + corr * .4, 1400 + salto, .82, {**p, **ropa}, poses[j + 1], e["otros"][1], T)
                    sube = -abs(math.sin(T * 7 + 2)) * 60 if e.get("final") else -520 * max(0, 1 - t * 3.2) ** 2 if e.get("salta") else 0
                    ropa = puesto if e.get("puesta") else {"remera": "#F2C14E", "signo": signo}
                    persona(g, 540 + corr, 1445 + sube, .98, {**raro, **ropa}, poses[0], e["raro"][1], T, .03 * math.sin(T * 9) if e["raro"][1] == "risa" else 0)
                c.restore()
                if e.get("rayos") or e.get("estampa"):
                    for q, (X, Y, v, fz, col) in enumerate(papel):
                        c.save(); c.translate(X + 40 * math.sin(T * 2 + fz), (Y + v * t) % 2300 - 200); c.rotate(T * 4 + fz); c.scale(1, .1 + abs(math.cos(T * 6 + fz))); c.rectangle(-13, -9, 26, 18); g.forma(col, None); c.restore()
                lado = 1 if n % 2 == 0 else -1
                if objetos[n]:
                    k = resorte(t, .45); g.imagen(objetos[n], 540 - lado * 300, 1130 + 8 * math.sin(T * 4), .84 * k, -lado * .1 + .05 * math.sin(T * 3))
                if globos[n]: globo(g, globos[n], 540 + lado * min(300, 500 - globos[n].get_width() / 2), 505, resorte(t, .3) * min(1, max(0, (seg - t) * 9)), lado)
                if carteles[n]: g.imagen(carteles[n], 540, 285, resorte(t, .12) * (1 + .012 * math.sin(T * 5)), -.045 + .012 * math.sin(T * 2.2))
                for q, sup, y in reversed(subs[n]):
                    if q <= t or q == subs[n][0][0]: c.set_source_surface(sup, 0, y + 70); c.paint(); break
                if t < .07 and n: c.set_source_rgba(1, 1, 1, .8 if e.get("estampa") else .35); c.paint()
                sale.stdin.write(bytes(lienzo.get_data()))
                if i == int(total * .6): muestras.append(Image.frombuffer("RGB", (W, H), bytes(lienzo.get_data()), "raw", "BGRX").resize((270, 480)))
                if n == 0 and i == int(.9 * FPS): Image.frombuffer("RGB", (W, H), bytes(lienzo.get_data()), "raw", "BGRX").save(destino.with_suffix(".jpg"), quality=92)
            if not e.get("estampa"): antes = metas
        sale.stdin.close(); assert sale.wait() == 0, "falló ffmpeg"
        marcas = [(a, "impacto" if n == 5 else "barrido") for n, (a, *_) in enumerate(linea) if n]
        cine.mezclar(tmp, "persecucion", linea[5][0], marcas, [(a, x, hz) for a, _, _, x, hz in linea], reloj, destino)
    hoja = Image.new("RGB", (270 * 9, 480))
    for i, m in enumerate(muestras): hoja.paste(m, (270 * i, 0))
    hoja.save(cine.RAIZ / "fandom/amigo.jpg", quality=82)
    print(f"{tema}: {reloj:.1f} s", flush=True)


def texto_globo(texto):
    f = ImageFont.truetype(str(cine.RAIZ / "fuentes/Bangers-Regular.ttf"), 86)
    im = Image.new("RGBA", (int(f.getlength(texto)) + 50, 112)); ImageDraw.Draw(im).text((im.width / 2, 56), texto, font=f, fill=TINTA, anchor="mm")
    return superficie(im)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tema", choices=GUIONES)
    ap.add_argument("--publicar", action="store_true")
    a = ap.parse_args()
    historial = json.loads((cine.RAIZ / "fandom/historial.json").read_text(encoding="utf-8"))
    dia = next(d for d in reversed(historial) if a.tema in (None, d["tema"]))
    registro = f"amigo-{dia['fecha']}"
    if a.publicar and any(f["tiempo"] == registro for f in csv.DictReader(publicar.REGISTRO.open(encoding="utf-8"))):
        print("El de este carrusel ya salió.")
        return
    lugar, frases = guion(dia["tema"], historial)
    destino = cine.RAIZ / "salida/amigo.mp4"
    destino.parent.mkdir(exist_ok=True)
    primera = dia["estampas"][0]
    armar(dia["tema"], frases, lugar, traer_estampa(dia), fandom.MAQUETAS[primera["maqueta"]][0] == "negra", registro, destino)
    if not a.publicar:
        return
    texto = (f"{frases[0][0]} 😂\n\nEtiquetalo sin decirle nada 👇\n\nLas 8 remeras de {fandom.TEMAS[dia['tema']][0]} están en el carrusel del perfil. ¿Querés otra? {publicar.PROPIO}: link en la bio o WhatsApp al +{publicar.WHATSAPP}\n\n"
             f"Diseño original. Estampa y voz hechas con IA.\n\n{fandom.TEMAS[dia['tema']][4]} #EseAmigo #Humor #RemerasPersonalizadas #Cordoba #TownEstiloUrbano")
    try:
        tapa = publicar.subir_fotos([destino.with_suffix(".jpg")])[0]
    except (Exception, SystemExit) as e:
        print(f"::warning::Sin portada: {e!r}"[:300])
        tapa = None
    media = publicar.publicar("reel", [destino], texto, portada=tapa)
    with publicar.REGISTRO.open("a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([datetime.now(ZoneInfo("America/Argentina/Cordoba")).date(), registro, "reel", media])
    print(f"Publicado: {media}")


if __name__ == "__main__":
    main()
