"""Corto especial: el que saltó del Burj Khalifa y cayó en la tienda. Se genera con --campania paracaidas."""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from animacion import ELENCO, H, INK, W, Set, camara, clamp, col, confeti, ease, glow, grad, mix, nube, pie, spring, superficie, toma_dialogo, toma_placa
from contenido import MARCA

# (quién habla: "N" es la narradora, texto, tamaño, si va arriba)
GUION = [
    ("N", "¡Saltó del edificio más alto del mundo!", 92, True),
    ("N", "Nico soñaba con esto desde chico: tirarse en paracaídas del Burj Khalifa, en Dubái.", 60, False),
    ("Paracaidista", "¡Estoy volando! ¡Mirá, mamá, sin manos!", 68, False),
    ("N", "El paracaídas se abrió perfecto. Hasta que las cuerdas se empezaron a cortar. Una por una.", 60, False),
    ("Paracaidista", "¡Nooo! ¡Y justo hoy me puse la remera vieja!", 68, True),
    ("N", "Cayó, cayó y cayó. Y se salvó, porque aterrizó en Town Estilo Urbano, sobre una montaña de remeras.", 60, True),
    ("Vendedora", "¡Hola! ¿Qué te estampamos?", 68, False),
    ("Paracaidista", "Una que diga: «Sobreviví».", 68, False),
    ("N", "Vos también podés caer en la tienda. Pero por la puerta, mejor.", 60, False),
]
EPIGRAFE = ("¡Saltó del edificio más alto del mundo! 🪂\n\nNico se tiró en paracaídas del Burj Khalifa, se le cortaron las cuerdas… y se salvó porque cayó en la tienda, sobre una montaña de remeras.\n\n"
            "Vos también podés caer en Town Estilo Urbano. Pero por la puerta, mejor. 😅\n\n¿Qué frase le pondrías a tu remera de sobreviviente? 👇\n\n"
            "👕 Remeras de varios colores y buzos canguro negros, desde una prenda hasta todo el grupo. Hechas en Córdoba, con envíos a todo el país.")
HASHTAGS = "#RemerasPersonalizadas #Paracaidismo #BurjKhalifa #Humor #Animacion #EstampadoDTF #Cordoba #Argentina"
COLORES = ("#D9573F", "#FFFFFF", "#EBC05F", "#5F82A8", "#7FA07A", "#1C1C20", "#EE9FA8", "#8E6AA5")
_r = random.Random(5)
PILA = sorted(((_r.gauss(0, 150), _r.uniform(0, 1), _r.uniform(-.9, .9), _r.choice(COLORES)) for _ in range(46)), key=lambda q: q[1])
VUELAN = [(_r.uniform(-620, 620), _r.uniform(900, 1750), _r.uniform(-7, 7), _r.choice(COLORES)) for _ in range(22)]
TORRES = [(_r.uniform(-140, W+60), _r.uniform(130, 460), _r.uniform(70, 150), _r.choice(("#D8B7A6", "#C9A6A8", "#E3C7A8", "#BFA3B5"))) for _ in range(16)]


def cartel():
    im = Image.new("RGBA", (860, 150)); dr = ImageDraw.Draw(im); f = ImageFont.truetype(str(Path(__file__).parent / "fuentes/Lora.ttf"), 78)
    f.set_variation_by_axes([700]); dr.text((430, 75), MARCA, font=f, fill="#FFF7E6", anchor="mm"); return superficie(im)


def escena(placa, estampas):
    return {"tienda": Set("tienda", "dia"), "calle": Set("calle", "dia"), "cartel": cartel(), "placa": placa, "estampas": estampas, "p1": "Vendedora", "p2": "Paracaidista"}


def remerita(g, x, y, s, rot, color):
    c = g.c; c.save(); c.translate(x, y); c.rotate(rot); c.scale(s, s)
    g.path([(-34, -92), (-70, -78), (-128, -20), (-92, 18), (-74, 2), (-74, 96), (74, 96), (74, 2), (92, 18), (128, -20), (70, -78), (34, -92), (0, -74)]); g.f(col(color), 4.5); c.restore()


def ciudad(g, t):
    """Cielo, sol y rascacielos bajos en el horizonte."""
    c = g.c; grad(c, -400, 1500, ["#6FB1DE", "#A9D3EA", "#F6E3C6", "#F9D3A6"], -400, W+800); glow(c, 860, 520, 420, (1, .97, .8), .9); g.el(860, 520, 74, 74); g.f((1, .98, .88))
    for x, y, s in ((120, 640, 1.), (780, 860, 1.2), (420, 330, .8), (1010, 250, .9)): nube(g, x+t*9, y, s)
    c.rectangle(-400, 1490, W+800, 1000); g.f(col("#E8CB9C"))
    for x, h, w, q in TORRES: c.rectangle(x, 1560-h, w, h+20); g.f(col(q), 3.5)


def rascacielos(g, t):
    """La torre entera: escalones que se afinan hasta la aguja. La punta queda en (540, 430)."""
    c = g.c; ciudad(g, t)
    pisos = [(170, 1600, 1330), (142, 1330, 1130), (112, 1130, 940), (84, 940, 770), (56, 770, 640), (32, 640, 540)]
    for q in (-1, 1):
        for i, (w, y1, y0) in enumerate(pisos[:-1]): g.rr(540+(w*.5 if q > 0 else -w*1.05), y0+70, w*.55, y1-y0-60, 14); g.f(col("#A9C3D3"), 4)
    for w, y1, y0 in pisos:
        g.rr(540-w*.62, y0, w*1.24, y1-y0+14, min(22, w*.4)); g.f(col("#CFE0E8"), 4.5)
        for y in range(int(y0)+26, int(y1), 24): g.line([(540-w*.5, y), (540+w*.5, y)], 3, col("#8FAFC2"), 0)
        g.line([(540, y0+14), (540, y1)], 5, col("#F3FAFC"), 0)
    g.line([(540, 540), (540, 452)], 12, col("#CFE0E8"), 3); g.rr(512, 440, 56, 14, 5); g.f(col("#8FAFC2"), 3)


def cayendo(g, t, vel, torre=True):
    """Cielo que pasa hacia arriba, con la torre al costado."""
    c = g.c; grad(c, 0, H, ["#5FA5D8", "#9CCBE8", "#DCEBE6"])
    for i, (x, s) in enumerate(((180, 1.5), (840, 1.9), (560, 1.1), (980, 1.2), (330, 2.1))): nube(g, x, (H+500)-((t*vel*(.45+.12*i)+i*520) % (H+800)), s)
    if torre:
        c.rectangle(-20, -10, 190, H+20); g.f(col("#CFE0E8"), 5)
        for i in range(24): y = H+90-((t*vel*1.6+i*90) % (H+180)); g.line([(-10, y), (166, y)], 7, col("#8FAFC2"), 0)
        g.line([(84, 0), (84, H)], 7, col("#F3FAFC"), 0)
    for i in range(16):
        x = 230+(i*197) % 830; y = H+200-((t*vel*2.4+i*331) % (H+500)); c.move_to(x, y); c.line_to(x, y+150); c.set_source_rgba(1, 1, 1, .5); c.set_line_width(6); c.set_line_cap(1); c.stroke()


def nico(g, x, y, s, t, **k): pie(g, ELENCO["Paracaidista"], x, y, s, t, **k)


def toma_cima(g, t, D, e, b):
    c = g.c; c.save(); camara(c, 1.02+.08*ease(t/D), 540, 1000); ciudad(g, t)
    for x, y, s in ((40, 1500, 2.2), (520, 1640, 2.8), (980, 1500, 2.3)): nube(g, x+12*t, y, s)
    c.rectangle(400, 1380, 280, 700); g.f(col("#CFE0E8"), 5)
    for y in range(1430, 2000, 44): g.line([(416, y), (664, y)], 6, col("#8FAFC2"), 0)
    g.rr(340, 1330, 400, 60, 14); g.f(col("#8FAFC2"), 5)
    a = 14*math.sin(t*6); nico(g, 540, 826, 1.0, t, boca=.4, animo=1.3, giro=.2, manos=((-240, -120+a), (240, -120-a)), paso=0, inc=.05*math.sin(t*3)); c.restore()


def toma_torre(g, t, D, e, b):
    c = g.c; u = ease(t/(D*.72)); c.save(); camara(c, .92*(3.0/.92)**u, 540, 1050+(470-1050)*u); rascacielos(g, t)
    v = max(0, t-D*.8)
    x, y = 540+190*v, 440-73-150*v+620*v*v
    nico(g, x, y, .145, t, boca=.5*(v > 0), animo=1.2, manos=((-240, -110), (240, -110)) if v > 0 else ((-108, 262), (120+100*ease((t-D*.4)/.4), 262-380*ease((t-D*.4)/.4)+22*math.sin(t*8))), paso=t*12 if v > 0 else 0, corr=.7*min(1, v*1.6)); c.restore()


def toma_vuelo(g, t, D, e, b):
    cayendo(g, t, 900); k = 20*math.sin(t*9)
    nico(g, 600+40*math.sin(t*1.8), 800+34*math.sin(t*2.3), 1.3, t, boca=b[2](t), animo=1.3, giro=.2, manos=((-250, -70+k), (250, -70-k)), paso=t*8, inc=.06*math.sin(t*4), corr=.16*math.sin(t*1.7))


def toma_cuerdas(g, t, D, e, b):
    c = g.c; n = 6; cortes = [D*(.52+.062*i) for i in range(n)]; fin = cortes[-1]+.12; v = max(0, t-fin)
    cayendo(g, t+v*v*.8, 210, False); rotas = sum(t > q for q in cortes)
    abre = spring(t/.9) if t < 2 else 1; lad = .06*math.sin(t*1.9)+.03*rotas*math.sin(t*9)*(rotas < n)
    c.save(); c.translate(540, 870); c.scale(.82, .82); c.rotate(lad); px, py = 0, 130+1700*v*v
    cy = -560-900*v*v; aw = 430*max(.05, abre)
    borde = [(-aw+2*aw*i/(n-1), cy+150+(40 if 0 < i < n-1 else 0)) for i in range(n)]
    orden = (0, 5, 2, 4, 1, 3)
    for i in range(n):
        q = t-cortes[orden.index(i)]; bx, by = borde[i]; hx, hy = px+(-78 if i < 3 else 78), py-6
        if q < 0: g.line([(bx, by), (hx, hy)], 5, col("#FFF7E6"), 2)
        else:
            z = 34*math.sin(q*14)*math.exp(-q*1.5); g.line([(bx, by), (bx+z, by+90), (bx-z, by+190)], 5, col("#FFF7E6"), 2)
            if v == 0: g.line([(hx, hy), (hx+(z+50)*(-1 if i < 3 else 1), hy-50), (hx+80*(-1 if i < 3 else 1), hy+50)], 5, col("#FFF7E6"), 2)
            if q < .3:
                mx, my = (bx+hx)/2, (by+hy)/2
                for a in range(8): r0, r1 = 24+110*q, 60+260*q; w = a*math.pi/4; g.line([(mx+r0*math.cos(w), my+r0*math.sin(w)), (mx+r1*math.cos(w), my+r1*math.sin(w))], 9, col("#F2C84F"), 3)
    for i in range(n-1):
        x0, x1 = borde[i][0], borde[i+1][0]; f0, f1 = x0/aw, x1/aw; tope = lambda f: cy-210*math.sqrt(max(0, 1-f*f))
        c.move_to(x0, borde[i][1]); c.curve_to(x0+(x1-x0)*.3, borde[i][1]-46, x0+(x1-x0)*.7, borde[i+1][1]-46, x1, borde[i+1][1]); c.curve_to(x1, cy+20, x1*.72, tope(f1*.8), x1*.42, cy-206); c.line_to(x0*.42, cy-206); c.curve_to(x0*.72, tope(f0*.8), x0, cy+20, x0, borde[i][1]); c.close_path(); g.f(col(("#D9573F", "#FBF3E2", "#EBC05F", "#FBF3E2", "#D9573F")[i]), 5)
    miedo = ease((t-cortes[0])/.3)
    nico(g, px, py, 1.0, t, boca=.75*miedo, animo=1.1-2*miedo, mira=.5*math.sin(t*7)*miedo, manos=((-150-60*miedo, -120-20*math.sin(t*12)*miedo), (150+60*miedo, -120+20*math.sin(t*12)*miedo)), paso=t*(1.5+10*miedo), inc=-.08*miedo)
    c.restore()


def toma_grito(g, t, D, e, b):
    cayendo(g, t, 1900); s = 1.75+.1*ease(t/D); k = 40*math.sin(t*17)
    nico(g, 590+16*math.sin(t*13), 1090+14*math.sin(t*15), s, t, boca=max(.25, b[4](t)), animo=-.8, giro=.15*math.sin(t*5), manos=((-200, -130+k), (200, -130-k)), paso=t*17, inc=.10*math.sin(t*8), corr=.20*math.sin(t*3.1))


def toma_tienda(g, t, D, e, b):
    c = g.c; gol = D*.5; q = t-gol; sac = 26*math.exp(-5*q)*math.sin(q*48) if q > 0 else 0
    c.save(); camara(c, 1.02+.10*ease(t/D), 540, 1110); c.translate(sac*.5, sac); e["calle"].pintar(g, t)
    g.rr(70, 700, 940, 690, 16); g.f(col("#F4E3BC"), 6); g.rr(110, 720, 860, 150, 20); g.f(col("#8E2F3C"), 6); c.set_source_surface(e["cartel"], 110, 720); c.paint()
    for x in (120, 700): g.rr(x, 980, 260, 330, 12); g.f(col("#BFE0EE"), 6); remerita(g, x+130, 1150, 1.0, .03*math.sin(t*2+x), "#D9573F" if x < 500 else "#5F82A8")
    g.rr(420, 960, 240, 430, 12); g.f(col("#7A4A2E"), 6)
    for i in range(10): c.rectangle(90+i*90, 880, 90, 74); g.f(col("#D9573F" if i % 2 else "#FFF7E6"), 4); g.el(135+i*90, 954, 45, 22); g.f(col("#D9573F" if i % 2 else "#FFF7E6"), 4)
    hund = 1-.35*math.exp(-6*q)*math.cos(q*16) if q > 0 else 1
    def pila(desde, hasta):
        for x, a, rot, cc in PILA:
            if desde <= a < hasta: remerita(g, 540+x*(1.75-1.05*a)*(2-hund), 1560+70-330*a*hund, .8, rot, cc)
    g.el(540, 1665, 420*(1 if q > 0 else .9), 34); g.f(INK, a=.2)
    pila(.55, 1.01)
    if q <= 0:
        u = t/gol; y = -600+(1310+600)*u**2.6; nico(g, 540, y, .8, t, boca=.8, animo=-.8, manos=((-200, -150+30*math.sin(t*19)), (200, -150-30*math.sin(t*19))), paso=t*18, corr=.25*math.sin(t*6))
    elif q > .55:
        c.save(); c.rectangle(0, 0, W, 1600); c.clip(); s = spring((q-.55)/.9); nico(g, 540, 1560-300*s, .95, t, boca=.12, mira=.8*math.sin(t*4), animo=.3+.7*ease((q-1.2)/.5), manos=((-150, 120), (150, 120)), paso=None, inc=.16*math.sin(t*4)*math.exp(-.5*max(0, q-.5))); c.restore()
        remerita(g, 540+20, 1560-300*s-214, .62, -.35+.05*math.sin(t*3), "#EE9FA8")
    pila(0, .55)
    if q > 0:
        for vx, vy, w, cc in VUELAN:
            yy = 1400-vy*q+1500*q*q
            if yy < H+300: remerita(g, 540+vx*q, yy, .62, w*q, cc)
        for a in range(12):
            if q < .4: w = math.pi+a*math.pi/11; r0, r1 = 160+700*q, 260+900*q; g.line([(540+r0*math.cos(w), 1430+r0*math.sin(w)), (540+r1*math.cos(w), 1430+r1*math.sin(w))], 14, col("#F2C84F"), 4)
    c.restore()


def toma_final(g, t, D, e, b):
    c = g.c; c.save(); camara(c, 1.18+.08*ease(t/D), 540, 1130); e["tienda"].pintar(g, t, luces=False); u = ease(t/.8)
    a, k = 8*math.sin(t*4)**2, 10*math.sin(t*5); n = dict(ELENCO["Paracaidista"], ropa="#FFFFFF")
    pie(g, ELENCO["Vendedora"], 750, 1060-a, 1.08, t, .2, -.5, 1.2, -.4, ((-112, 262), (112+100*u, 262-405*u+k)), 0, .04*math.sin(t*3), fase=1)
    pie(g, n, 370, 1050-8*math.sin(t*4+1)**2, 1.12, t, .35, .3, 1.3, .3, ((-112-100*u, 262-405*u-k), (112, 262)), 0, .04*math.sin(t*3+1), e["estampas"][0]); confeti(g, t); c.restore()


def tomas(e, b):
    d = dict(e, set=e["tienda"])
    propias = [lambda g, t, D, e, f=f: f(g, t, D, e, b) for f in (toma_cima, toma_torre, toma_vuelo, toma_cuerdas, toma_grito, toma_tienda)]
    return [*propias, lambda g, t, D, e: toma_dialogo(g, t, D, d, "1", b[6]), lambda g, t, D, e: toma_dialogo(g, t, D, d, "2", b[7]), lambda g, t, D, e: toma_final(g, t, D, e, b), toma_placa]
