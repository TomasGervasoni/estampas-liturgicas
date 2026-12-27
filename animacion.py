"""Dibuja y anima los cortos por código (cairo): sin IA, sin cupos y siempre con la estampa exacta."""
import math
import random
import subprocess
from pathlib import Path

import cairocffi as C
import numpy as np

W, H, FPS = 1080, 1920, 30
INK = (.29, .18, .17)
FUNDIDO = .3


def col(h): h = h.lstrip("#"); return tuple(int(h[i:i+2], 16)/255 for i in (0, 2, 4))
def mix(a, b, t): return tuple(x+(y-x)*t for x, y in zip(a, b))
def clamp(x, a=0., b=1.): return max(a, min(b, x))
def ease(x): x = clamp(x); return x*x*(3-2*x)
def spring(x): return 0 if x <= 0 else 1-math.exp(-6*x)*math.cos(11*x)
class G:
    """Pincel: relleno plano + contorno de tinta."""
    def __init__(s, c): s.c = c
    def f(s, color, lw=0, ink=INK, a=1):
        s.c.set_source_rgba(*color, a)
        if lw: s.c.fill_preserve(); s.c.set_source_rgba(*ink, 1); s.c.set_line_width(lw); s.c.stroke()
        else: s.c.fill()
    def path(s, pts, close=True):
        """Curva suave (Catmull-Rom) por los puntos."""
        n = len(pts); s.c.move_to(*pts[0])
        for i in range(n if close else n-1):
            p0 = pts[(i-1) % n] if close or i > 0 else pts[0]; p1 = pts[i]; p2 = pts[(i+1) % n]; p3 = pts[(i+2) % n] if close or i+2 < n else pts[-1]
            s.c.curve_to(p1[0]+(p2[0]-p0[0])/6, p1[1]+(p2[1]-p0[1])/6, p2[0]-(p3[0]-p1[0])/6, p2[1]-(p3[1]-p1[1])/6, *p2)
        if close: s.c.close_path()
    def el(s, x, y, rx, ry, rot=0):
        s.c.save(); s.c.translate(x, y); s.c.rotate(rot); s.c.scale(rx, ry); s.c.new_sub_path(); s.c.arc(0, 0, 1, 0, 2*math.pi); s.c.restore()
    def rr(s, x, y, w, h, r):
        c = s.c; c.new_sub_path(); c.arc(x+w-r, y+r, r, -math.pi/2, 0); c.arc(x+w-r, y+h-r, r, 0, math.pi/2); c.arc(x+r, y+h-r, r, math.pi/2, math.pi); c.arc(x+r, y+r, r, math.pi, 1.5*math.pi); c.close_path()
    def line(s, pts, w, color, ink=4.5):
        """Trazo grueso con contorno: brazos, piernas, patas."""
        c = s.c; c.set_line_cap(C.LINE_CAP_ROUND); c.set_line_join(C.LINE_JOIN_ROUND)
        for ww, cc in (((w+2*ink), INK), (w, color)) if ink else ((w, color),):
            c.move_to(*pts[0])
            if len(pts) == 3: 
                (x0, y0), (x1, y1), (x2, y2) = pts; c.curve_to(x0+(x1-x0)*.75, y0+(y1-y0)*.75, x2+(x1-x2)*.75, y2+(y1-y2)*.75, x2, y2)
            else:
                for p in pts[1:]: c.line_to(*p)
            c.set_source_rgb(*cc); c.set_line_width(ww); c.stroke()
def codo(a, b, l1, l2, lado):
    dx, dy = b[0]-a[0], b[1]-a[1]; d = min(math.hypot(dx, dy), l1+l2-1) or 1; k = (l1*l1-l2*l2+d*d)/(2*d); h = math.sqrt(max(0, l1*l1-k*k)); u = (dx/math.hypot(dx, dy), dy/math.hypot(dx, dy))
    return (a[0]+u[0]*k-u[1]*h*lado, a[1]+u[1]*k+u[0]*h*lado)


# ---------- Personajes ----------
B = dict(tunica=1)  # vestimenta bíblica
ELENCO = {
    "Jesús": dict(B, piel="#D9A177", pelo="#5A3626", est="largo", barba=1, ropa="#F1E6D0", manto="#B5483F"),
    "María": dict(B, piel="#E3B08A", pelo="#4A2E24", est="corto", mujer=1, ropa="#F6F0E4", velo="#8DB9DC"),
    "José": dict(B, piel="#D29A6E", pelo="#4E3325", est="corto", barba=1, ropa="#D8AE62", manto="#7A5238"),
    "Gabriel": dict(B, piel="#EBC09A", pelo="#D9A552", est="rulos", ropa="#FFF9EA", alas=1, aureola=1),
    "Isabel": dict(B, piel="#DDAA84", pelo="#C9C2C0", est="corto", mujer=1, mayor=1, ropa="#A7785C", velo="#DDB45C"),
    "Juan": dict(B, piel="#C98C5E", pelo="#3A241C", est="largo", barba="larga", ropa="#9A6B45"),
    "Andrés": dict(B, piel="#C98C5E", pelo="#2C1D1B", est="rulos", barba=1, ropa="#7FA07A"),
    "Pedro": dict(B, piel="#D29A6E", pelo="#A39A96", est="corto", barba="larga", mayor=1, ropa="#6F95B5", manto="#C9A56A"),
    "Tomás": dict(B, piel="#D9A177", pelo="#6B4128", est="corto", barba=1, ropa="#4F7A66"),
    "Magdalena": dict(B, piel="#E3B08A", pelo="#9A4B2E", est="largo", mujer=1, ropa="#E8D6B8", velo="#E58B77"),
    "Samaritana": dict(B, piel="#C98C5E", pelo="#2A1C1E", est="largo", mujer=1, ropa="#E2B873", velo="#8E6AA5"),
    "Verónica": dict(B, piel="#E3B08A", pelo="#5A3626", est="corto", mujer=1, ropa="#C98F7A", velo="#B9BEC6"),
    "Simón": dict(B, piel="#7E4F35", pelo="#201618", est="corto", ropa="#C1683E"),
    "Hijo": dict(B, piel="#D9A177", pelo="#6B4128", est="corto", ropa="#B39A7C"),
    "Padre": dict(B, piel="#DDAA84", pelo="#F0ECE8", est="corto", barba="larga", mayor=1, ropa="#8A3547", manto="#D8AE62"),
    "Cleofás": dict(B, piel="#D29A6E", pelo="#5A3A28", est="corto", barba=1, ropa="#B98A5A", manto="#5C7A8C"),
    "Pastor": dict(B, piel="#C98C5E", pelo="#3A241C", est="rulos", ropa="#EADFC8", manto="#A98058"),
    "Fiel": dict(B, piel="#D29A6E", pelo="#DAD5D2", est="corto", mujer=1, mayor=1, ropa="#94704F", velo="#F6F0E4"),
    "Abuela": dict(piel="#EFC1A0", pelo="#ECE8EA", est="rodete", ropa="#6E9C88", lentes=1, flores=1, mayor=1, mujer=1, falda=1),
    "Nieto": dict(piel="#D99A6C", pelo="#3A2622", est="rulos", ropa="#EADFC8"),
    "Hermano": dict(piel="#DDAA84", pelo="#5A3A28", est="corto", barba=1, ropa="#6F95B5"),
    "Amiga": dict(piel="#D99A6C", pelo="#2F2022", est="largo", mujer=1, ropa="#EBC05F"),
    "Mamá": dict(piel="#E3B08A", pelo="#6B4128", est="cola", mujer=1, ropa="#7FA07A"),
    "Papá": dict(piel="#D29A6E", pelo="#3A2622", est="corto", bigote=1, ropa="#B5604A"),
    "Hija": dict(piel="#E3B08A", pelo="#5A3626", est="largo", mujer=1, ropa="#5F82A8"),
    "Nena": dict(piel="#D99A6C", pelo="#2F2022", est="cola", mujer=1, ropa="#EE9FA8", guardapolvo=1, alto=.68, cabeza=1.12),
    "Seño": dict(piel="#EFC1A0", pelo="#B8552F", est="rulos", mujer=1, ropa="#FBF8F0", guardapolvo=1),
    "Alumno": dict(piel="#DDAA84", pelo="#6B4128", est="corto", ropa="#9AA3AE"),
    "Obrero": dict(piel="#C98C5E", pelo="#8A8280", est="corto", bigote=1, mayor=1, ropa="#5F82A8", gorro="casco"),
    "Enfermera": dict(piel="#C98C5E", pelo="#2F2022", est="rodete", mujer=1, ropa="#9CCFBE", gorro="cofia"),
    "Peregrina": dict(piel="#D99A6C", pelo="#3A2622", est="corto", mujer=1, mayor=1, ropa="#D98A5B", gorro="gorra"),
    "Murguero": dict(piel="#C98C5E", pelo="#2F2022", est="rulos", ropa="#8E4FA0", manto="#EBC05F"),
    "Guitarrero": dict(piel="#C98C5E", pelo="#B9B2AE", est="corto", barba=1, mayor=1, ropa="#F1E6D0", gorro="sombrero"),
    "Paracaidista": dict(piel="#D99A6C", pelo="#5A3626", est="rulos", ropa="#E8703F", gorro="casco"),
    "Vendedora": dict(piel="#E3B08A", pelo="#2F2022", est="cola", mujer=1, ropa="#1C1C20"),
    "Abuelo": dict(piel="#EFC1A0", pelo="#F0ECE8", est="corto", bigote=1, mayor=1, ropa="#94704F", gorro="boina"),
}
GRUPO = [
    dict(piel="#E2AB80", pelo="#6B4226", est="corto", ropa="#2F4668", barba=1), dict(piel="#A86C46", pelo="#2A1C1E", est="cola", ropa="#DCC9A2", mujer=1),
    dict(piel="#8A5638", pelo="#201618", est="corto", ropa="#FFFFFF"), dict(piel="#F0C6A4", pelo="#D9A441", est="corto", ropa="#6F7B4C"),
    dict(piel="#F0C6A4", pelo="#A4502E", est="largo", ropa="#8A2F3A", mujer=1), dict(piel="#D99A6C", pelo="#2A1C1E", est="rulos", ropa="#1C1C20", buzo=1),
    dict(piel="#EFC1A0", pelo="#ECE8EA", est="rodete", ropa="#FFFFFF", lentes=1, mayor=1, mujer=1)]


def cabeza(g, p, t, boca=0, mira=0, animo=1, giro=0, inc=0, fase=0):
    """Cabeza centrada en (0,0), unos 200 de alto. mira/giro en -1..1; boca 0..1."""
    c = g.c; piel, pelo = col(p["piel"]), col(p["pelo"]); som = mix(piel, (.55, .2, .25), .28); lw = 4.5; gx = giro*20
    c.save(); c.rotate(inc)
    e = p["est"]
    # pelo de atrás
    velo = p.get("velo")
    if p.get("aureola"): glow(c, 0, -20, 260, (1, .93, .68), .55)
    if velo: g.path([(-104, -40), (-74, -128), (0, -150), (74, -128), (104, -40), (124, 90), (146, 210), (0, 250), (-146, 210), (-124, 90)]); g.f(mix(col(velo), INK, .18), lw)
    if e == "largo": g.path([(-98, -40), (-60, -118), (0, -132), (64, -116), (100, -40), (112, 70), (96, 150), (40, 132), (-40, 132), (-98, 152), (-114, 70)]); g.f(pelo, lw)
    if e == "cola": g.path([(70, -80), (130, -90), (158, -20), (140, 60), (112, 40), (110, -20)]); g.f(pelo, lw)
    if e == "rodete": g.el(-gx*.8, -138, 47, 42); g.f(pelo, lw); g.path([(-99, 10), (-104, -50), (-70, -112), (0, -130), (70, -112), (104, -50), (99, 10), (70, 40), (-70, 40)]); g.f(pelo, lw)
    if e == "rulos":
        bolas = [(-92, -34, 34), (-88, -82, 38), (-52, -118, 42), (0, -134, 44), (52, -118, 42), (88, -82, 38), (94, -34, 34)]
        for x, y, r in bolas: g.el(x, y, r+3, r+3)
        g.c.set_source_rgb(*INK); c.fill()
    # orejas
    for sx in (-1, 1): g.el(sx*92-gx*.6, 8, 19, 26); g.f(piel, lw); g.el(sx*92-gx*.6, 10, 9, 14); g.f(som)
    # cara
    cara = [(-90, -30), (-74, -88), (0, -108), (74, -88), (90, -30), (84, 40), (48, 90), (0, 104), (-48, 90), (-84, 40)]
    g.path(cara); g.f(piel, lw)
    c.save(); g.path(cara); c.clip(); g.path([(52, -120), (130, -120), (130, 120), (0, 130), (50, 78), (74, 20)]); g.f(som, a=.38); c.restore()
    for sx in (-1, 1): g.el(sx*52+gx, 38, 21, 13); g.f((.95, .45, .38), a=.42)
    if p.get("barba") == "larga": g.path([(-88, 4), (-70, 32), (-40, 38), (0, 32), (40, 38), (70, 32), (88, 4), (84, 70), (52, 132), (0, 160), (-52, 132), (-84, 70)]); g.f(pelo, lw)
    elif p.get("barba"): g.path([(-88, 8), (-70, 34), (-40, 40), (0, 32), (40, 40), (70, 34), (88, 8), (80, 62), (44, 104), (0, 116), (-44, 104), (-80, 62)]); g.f(pelo, lw)
    # ojos
    ciclo = (t+fase*1.7) % 3.4; par = 1-math.exp(-((ciclo-2.9)/.055)**2)
    for sx in (-1, 1):
        x, y = sx*37+gx*1.25, -10
        if par < .35: c.set_line_cap(C.LINE_CAP_ROUND); c.move_to(x-14, y+2); c.curve_to(x-6, y+10, x+6, y+10, x+14, y+2); c.set_source_rgb(*INK); c.set_line_width(6); c.stroke()
        else:
            g.el(x+mira*5, y+1, 8.5, 12*par); g.f((.20, .12, .12)); g.el(x+mira*5+2.6, y-4, 2.9, 3.4*par); g.f((1, 1, 1))
            c.move_to(x-13, y-11); c.curve_to(x-5, y-17, x+5, y-17, x+13, y-11); c.set_line_cap(C.LINE_CAP_ROUND); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke()
        alza = -6*boca-3*animo
        c.move_to(x-18, y-30+alza+(3 if sx < 0 else -1)); c.curve_to(x-8, y-40+alza, x+8, y-40+alza, x+18, y-30+alza+(-1 if sx < 0 else 3)); c.set_line_cap(C.LINE_CAP_ROUND); c.set_source_rgb(*mix(pelo, INK, .45 if not p.get("mayor") else .25)); c.set_line_width(6.5); c.stroke()
        if p.get("mujer"): c.move_to(x+sx*17, y-10); c.line_to(x+sx*27, y-17); c.set_source_rgb(*INK); c.set_line_width(4.5); c.stroke()
        if p.get("mayor"):
            for k in (0, 1): c.move_to(x+sx*27, y+8+k*8); c.line_to(x+sx*37, y+5+k*12); c.set_source_rgba(*mix(piel, INK, .5), .8); c.set_line_width(3); c.stroke()
    if p.get("lentes"):
        for sx in (-1, 1): g.el(sx*37+gx*1.25, -8, 32, 31); c.set_source_rgba(1, 1, 1, .06); c.fill_preserve(); c.set_source_rgb(*col("#7A3E2B")); c.set_line_width(6.5); c.stroke()
        c.move_to(-6+gx*1.25, -12); c.curve_to(-2+gx, -18, 4+gx, -18, 7+gx*1.25, -12); c.stroke()
    # nariz
    c.move_to(-2+gx*1.7, 8); c.curve_to(14+gx*1.9, 20, 12+gx*1.9, 34, -5+gx*1.6, 31); c.set_source_rgb(*mix(piel, INK, .62)); c.set_line_width(5.5); c.stroke()
    # boca
    mx, my = gx*1.35, 60
    if p.get("bigote"): g.path([(mx, 42), (mx+30, 44), (mx+50, 60), (mx+24, 62), (mx, 54), (mx-24, 62), (mx-50, 60), (mx-30, 44)]); g.f(pelo, 4.5); my = 66
    if boca < .10:
        a = 9+9*animo; c.move_to(mx-26, my-3); c.curve_to(mx-12, my+a, mx+12, my+a, mx+26, my-3); c.set_source_rgb(*INK); c.set_line_width(6); c.stroke()
    else:
        w, h = 25-5*boca+5*animo, 8+27*boca
        forma = [(mx-w, my-3), (mx, my-5), (mx+w, my-3), (mx+w*.62, my+h*.72), (mx, my+h), (mx-w*.62, my+h*.72)]
        g.path(forma); g.f(col("#5B1A26"), 5.5); c.save(); g.path(forma); c.clip(); g.el(mx, my+h, w*.7, h*.45); g.f(col("#E0707A")); g.rr(mx-w*.75, my-9, w*1.5, 5+7*boca, 3); g.f((1, .98, .94)); c.restore()
        g.path(forma); c.set_source_rgb(*INK); c.set_line_width(5.5); c.stroke()
    # pelo de adelante
    if e == "rulos":
        for x, y, r in bolas: g.el(x, y, r-3, r-3)
        c.set_source_rgb(*pelo); c.fill()
        for x, y, r in ((-58, -82, 27), (-20, -92, 29), (22, -92, 28), (58, -80, 26)): g.el(x+gx*.6, y, r+2, r); 
        c.set_source_rgb(*pelo); c.fill()
        for x, y in ((-58, -110), (-4, -128), (50, -108), (-86, -66), (84, -62), (24, -92), (-30, -88)): c.new_sub_path(); c.arc(x, y, 14, 3.6, 5.6); c.set_source_rgba(*mix(pelo, (1, .8, .7), .28), 1); c.set_line_width(4.5); c.stroke()
    elif e == "rodete":
        g.path([(-94, -8), (-98, -62), (-52, -112), (6+gx, -114), (62, -106), (98, -60), (94, -8), (78, -52), (30+gx, -80), (-14+gx, -84), (-64, -56)]); g.f(pelo, lw)
        for q in (-1, 1): c.move_to(gx+q*10, -108); c.curve_to(q*50, -96, q*78, -70, q*86, -40); c.set_source_rgb(*mix(pelo, INK, .28)); c.set_line_width(4); c.stroke()
    elif e == "corto":
        g.path([(-95, -6), (-101, -70), (-58, -124), (10, -134), (72, -116), (101, -64), (94, -6), (82, -46), (44, -72), (0, -60), (-40, -78), (-80, -50)]); g.f(pelo, lw)
    elif e in ("largo", "cola"):
        g.path([(-96, 4), (-101, -66), (-54, -120), (6, -130), (66, -116), (101, -64), (96, 4), (84, -40), (40, -74), (-10, -88), (-50, -60), (-84, -34)]); g.f(pelo, lw)
        if e == "cola": g.el(92, -76, 14, 14); g.f(col("#E2AE4A"), 5)
    elif e == "pelado":
        for sx in (-1, 1): g.path([(sx*88, 4), (sx*100, -30), (sx*90, -66), (sx*76, -50), (sx*80, -20)]); g.f(pelo, 5)
        g.el(-26, -84, 24, 9, -.35); g.f((1, 1, 1), a=.35)
    if velo:
        g.path([(-100, 60), (-108, -50), (-62, -128), (0, -144), (62, -128), (108, -50), (100, 60), (128, 190), (92, 200), (84, 30), (74, -48), (36, -84), (-36, -84), (-74, -48), (-84, 30), (-92, 200), (-128, 190)]); g.f(col(velo), lw)
    if h := p.get("gorro"):
        if h == "casco": g.path([(-112, -56), (-92, -118), (0, -156), (92, -118), (112, -56), (60, -70), (-60, -70)]); g.f(col("#F2B544"), lw); g.rr(-14, -152, 28, 80, 10); g.f(col("#E09A2E"))
        if h == "sombrero": g.el(0, -80, 176, 24); g.f(col("#2B2226"), lw); g.path([(-84, -84), (-78, -150), (-20, -168), (30, -164), (80, -148), (84, -84), (0, -76)]); g.f(col("#2B2226"), lw)
        if h == "boina": g.path([(-108, -62), (-104, -120), (-10, -146), (96, -122), (120, -70), (60, -84), (-50, -84)]); g.f(col("#6B5B4E"), lw)
        if h == "gorra": g.path([(-100, -56), (-88, -120), (0, -146), (88, -120), (100, -56), (0, -78)]); g.f(col("#D9573F"), lw); g.path([(-20, -72), (60+gx, -80), (150+gx, -58), (120+gx, -44), (30, -54)]); g.f(col("#B8432F"), lw)
        if h == "cofia": g.rr(-44, -146, 88, 40, 10); g.f((1, 1, 1), lw); g.rr(-5, -140, 10, 28, 2); g.f(col("#D9573F")); g.rr(-14, -131, 28, 10, 2); g.f(col("#D9573F"))
    c.restore()


def torso(g, p, t, ancho=1., largo=330, print_=None, fase=0, vuelo=0):
    """Hombros en y=0. Devuelve los hombros."""
    c = g.c; ropa = col(p["ropa"]); som = mix(ropa, (.25, .1, .25), .22); w = 132*ancho; res = 1+.012*math.sin(t*2.1+fase)
    g.line([(0, -62), (0, 0)], 52, mix(col(p["piel"]), (.55, .2, .25), .2))
    forma = [(-46, -22), (-w, 14), (-w-6, 90), (-w+10, largo), (w-10, largo), (w+6, 90), (w, 14), (46, -22), (0, 2)]
    if p.get("buzo"): g.path([(-92, -28), (-66, -78), (0, -70), (66, -78), (92, -28), (0, 34)]); g.f(ropa, 4.5, (.42, .40, .44))
    def contorno():
        c.move_to(-46, -24); c.curve_to(-90, -14, -w, -8, -w-4, 44); c.line_to(-w+6-vuelo, largo); c.curve_to(-w/2, largo+vuelo*.4, w/2, largo+vuelo*.4, w-6+vuelo, largo); c.line_to(w+4, 44); c.curve_to(w, -8, 90, -14, 46, -24); c.curve_to(24, 12, -24, 12, -46, -24); c.close_path()
    c.save(); c.scale(res, 1); contorno(); g.f(ropa, 4.5)
    c.save(); contorno(); c.clip(); g.path([(w*.45, -40), (w+40, -40), (w+40, largo+20), (w*.1, largo+20), (w*.55, largo*.5)]); g.f(som, a=.55)
    if p.get("flores"):
        r = random.Random(3)
        for i in range(8):
            for j in range(5):
                x, y = -w+20+j*62+(i % 2)*30, 10+i*52; cc = col(r.choice(("#F2C46B", "#F08C7A", "#FBF3E2")))
                for k in range(5): g.el(x+9*math.cos(k*1.257), y+9*math.sin(k*1.257), 7, 7); 
                g.f(cc); g.el(x, y, 5, 5); g.f(col("#A8483F"))
    if p.get("manto"):
        m = col(p["manto"]); g.path([(-w-20, -40), (-30, -40), (40, 90), (96, largo+30), (-w-20, largo+30)]); g.f(m, 4.5)
        for q in (0, 34): c.move_to(-w+26+q, 20); c.curve_to(-w+60+q, 120, -20+q, 180, 4+q, largo); c.set_source_rgb(*mix(m, INK, .3)); c.set_line_width(3.5); c.stroke()
    elif p.get("tunica"): c.move_to(-w, 214); c.curve_to(-40, 228, 40, 228, w, 214); c.set_source_rgb(*mix(ropa, INK, .5)); c.set_line_width(13); c.stroke()
    if p.get("guardapolvo"):
        c.set_source_rgb(*mix(ropa, INK, .45)); c.set_line_width(4); c.move_to(0, 6); c.line_to(0, largo); c.stroke()
        for q in range(4): g.el(12, 50+q*62, 5, 5); g.f(mix(ropa, INK, .45))
    if p.get("buzo"): c.set_source_rgb(.42, .40, .44); c.set_line_width(4); c.move_to(-86, largo); c.line_to(-86, 262); c.line_to(-56, 232); c.line_to(56, 232); c.line_to(86, 262); c.line_to(86, largo); c.stroke()
    c.restore()
    if print_:
        s = print_; k = 188/s.get_height(); c.save(); c.translate(-k*s.get_width()/2, 34); c.scale(k, k); c.set_source_surface(s); c.get_source().set_filter(C.FILTER_BEST); c.paint(); c.restore()
    if p.get("buzo"):
        for x in (-20, 20): g.line([(x, 0), (x*1.1, 40)], 4, (.85, .84, .86), 0)
    elif not p.get("flores"):
        c.move_to(-46, -24); c.curve_to(-24, 12, 24, 12, 46, -24); c.set_source_rgb(*mix(ropa, INK, .5)); c.set_line_width(5); c.stroke()
    c.restore()
    return (-w+16, 36), (w-16, 36)


def brazo(g, p, a, m, lado, l=(118, 108), manga=.52, mano=True):
    ropa, piel = col(p["ropa"]), col(p["piel"]); k = codo(a, m, *l, lado); inkc = 6
    if p.get("buzo") or p.get("tunica") or p.get("guardapolvo"):
        g.line([a, k, m], 58 if p.get("tunica") else 50, ropa)
    else:
        g.line([a, k, m], 38, piel); q = (a[0]+(k[0]-a[0])*.72, a[1]+(k[1]-a[1])*.72); g.line([a, q], 52, ropa)
    g.el(a[0]+(13 if a[0] < 0 else -13), a[1]+2, 27, 27); g.f(ropa)
    if mano:
        g.el(m[0], m[1], 25, 25); g.f(piel, 4.5); an = math.atan2(m[1]-k[1], m[0]-k[0])
        for d in (-.5, 0, .5): 
            g.c.move_to(m[0]+10*math.cos(an+d), m[1]+10*math.sin(an+d)); g.c.line_to(m[0]+20*math.cos(an+d), m[1]+20*math.sin(an+d)); g.c.set_source_rgb(*mix(piel, INK, .55)); g.c.set_line_width(4); g.c.stroke()


def grad(c, y0, y1, cs, x0=0, w=W):
    gr = C.LinearGradient(0, y0, 0, y1)
    for i, h in enumerate(cs): gr.add_color_stop_rgb(i/(len(cs)-1), *col(h))
    c.set_source(gr); c.rectangle(x0, y0, w, y1-y0); c.fill()
def glow(c, x, y, r, cc, a):
    gr = C.RadialGradient(x, y, 0, x, y, r); gr.add_color_stop_rgba(0, *cc, a); gr.add_color_stop_rgba(1, *cc, 0); c.set_source(gr); c.rectangle(x-r, y-r, 2*r, 2*r); c.fill()
def camara(c, z, x=W/2, y=H/2): c.translate(W/2, H/2); c.scale(z, z); c.translate(-x, -y)

def pie(g, p, x, y, s, t, boca=0, mira=0, animo=1, giro=0, manos=None, paso=0, inc=0, print_=None, fase=0, corr=0, largo=300):
    """Figura entera o de medio cuerpo; (x, y) es la base del cuello."""
    c = g.c; c.save(); c.translate(x, y); c.scale(s, s); c.rotate(corr)
    piernas, falda, tunica = paso is not None, p.get("falda"), p.get("tunica")
    c.scale(p.get("alto", 1), p.get("alto", 1))
    if p.get("alas"):
        for sx in (-1, 1): g.path([(sx*30, 40), (sx*190, -170+8*math.sin(t*2)), (sx*330, -210+14*math.sin(t*2)), (sx*330, -60), (sx*290, 60), (sx*230, 170), (sx*150, 230), (sx*60, 200)]); g.f((1, .97, .88), 4.5, a=.95)
    if piernas:
        for sx, f in ((-1, 0), (1, math.pi)):
            a = math.sin(paso+f)*46; al = max(0, math.cos(paso+f))*20*(1 if paso else 0); g.line([(sx*34, largo-10), (sx*34+a*.6, largo+90), (sx*34+a, largo+190-al)], 30 if falda else 54, col(p["piel"]) if falda else col("#56648A")); g.el(sx*34+a+(10 if giro >= 0 else -10), largo+203-al, 33, 17); g.f(col("#6B2F35"), 6)
    hi, hd = (-116, 36), (116, 36)
    if manos and manos[0] and manos[0][2:] == (0,): brazo(g, p, hi, manos[0][:2], 1)
    if falda: g.path([(-118, largo-70), (-128, largo+20), (-150, largo+86), (0, largo+100), (150, largo+86), (128, largo+20), (118, largo-70)]); g.f(mix(col(p["ropa"]), INK, .12), 4.5)
    bata = bool(tunica and piernas)
    torso(g, p, t, largo=largo+200*bata, print_=print_, fase=fase, vuelo=(26+8*math.sin(paso or t*1.6))*bata)
    if bata:
        for q in (-62, 0, 60): c.move_to(q*.8, 262); c.line_to(q*1.35, largo+178); c.set_source_rgba(*mix(col(p["ropa"]), INK, .35), .8); c.set_line_width(3.5); c.stroke()
    c.save(); c.translate(giro*6, -112+2*math.sin(t*2.1+fase)); c.scale(p.get("cabeza", .9), p.get("cabeza", .9)); cabeza(g, p, t, boca, mira, animo, giro, inc, fase); c.restore()
    if manos:
        for a, m, l in ((hi, manos[0], 1), (hd, manos[1], -1)):
            if m and len(m) == 2: brazo(g, p, a, m, l)
    c.restore()


# ---------- Decorado ----------
CIELOS = {
    "noche": ["#26305E", "#46427A", "#8A5F92", "#E0A08C"], "atardecer": ["#B9A6DA", "#F0B9C4", "#FBD3A8", "#FBE3BE"],
    "amanecer": ["#A9C8E8", "#F3D3DA", "#FCE0BE", "#FFF0D2"], "dia": ["#8FC4E6", "#BFE0EE", "#E6F2EC", "#FBF3DC"], "gris": ["#9AA5B8", "#BAC0CC", "#D9D5D5", "#ECE3D8"]}
_r = random.Random(7)
ESTR = [(_r.uniform(0, W), _r.uniform(0, 760), _r.uniform(1.5, 4), _r.uniform(0, 6)) for _ in range(70)]
def estrellas(g, t):
    for x, y, r, f in ESTR: g.el(x, y, r, r); g.f((1, .95, .82), a=.45+.45*math.sin(t*2+f))
def guirnalda(g, t, y=430, caida=120):
    c = g.c
    for fila, (dy, ca, n) in enumerate(((0, caida, 9), (150, caida*.8, 8))):
        f = lambda u: (-30+u*(W+60), y+dy+ca*4*u*(1-u)-(60 if fila else 0)*u+5*math.sin(t*1.2+u*5+fila))
        for i in range(41): (c.move_to if i == 0 else c.line_to)(*f(i/40))
        c.set_source_rgb(*INK); c.set_line_width(5); c.stroke()
        for i in range(n):
            x, yy = f((i+.5)/n); b = .72+.28*math.sin(t*2.3+i*1.9+fila); glow(c, x, yy+22, 95, (1, .82, .4), .42*b); g.el(x, yy+24, 13, 17); g.f(mix(col("#F2B544"), (1, .97, .8), b), 4)
def fuego(g, t, t0, x, y, R, cc, n=18):
    u = t-t0; c = g.c
    if u < 0 or u > 2.1: return
    if u < .45:
        v = ease(u/.45); yy = H*.62+(y-H*.62)*v; c.move_to(x, yy+80*(1-v)+20); c.line_to(x, yy); c.set_source_rgba(1, .9, .6, .9); c.set_line_width(6); c.set_line_cap(C.LINE_CAP_ROUND); c.stroke(); return
    v = 1-(1-clamp((u-.45)/1.2))**3; a = 1-ease((u-1.1)/1.); glow(c, x, y, R*1.6, col(cc), .30*a*ease((u-.45)/.35)); c.set_line_cap(C.LINE_CAP_ROUND)
    for i in range(n):
        an = 2*math.pi*i/n; r = R*v*(1 if i % 2 else .7); gy = 60*(u-.45)**2; r0 = r*(.35+.55*clamp((u-.6)))
        c.move_to(x+r0*math.cos(an), y+r0*math.sin(an)+gy); c.line_to(x+r*math.cos(an), y+r*math.sin(an)+gy); c.set_source_rgba(*col(cc), a); c.set_line_width(8); c.stroke(); g.el(x+(r+13)*math.cos(an), y+(r+13)*math.sin(an)+gy, 6, 6); g.f((1, .95, .8), a=a)
def silla(g, x, y, s=1., lado=1):
    c = g.c; c.save(); c.translate(x, y); c.scale(s*lado, s); m, o = col("#B5713F"), col("#8E5430")
    g.line([(-62, 0), (-56, 190)], 17, o); g.line([(66, -8), (74, 176)], 17, o)
    for xx in (-70, 70): g.line([(xx, 0), (xx*.94, -250)], 19, m)
    for yy in (-228, -160, -92): g.line([(-60, yy), (60, yy)], 24, m)
    g.path([(-88, -12), (0, -24), (88, -12), (96, 20), (0, 32), (-96, 20)]); g.f(m, 6)
    g.line([(-84, 20), (-90, 206)], 19, m); g.line([(84, 20), (92, 206)], 19, m); c.restore()
def mesa(g, x0, x1, y, t):
    c = g.c
    for x in (x0+50, x1-50): g.line([(x, y+50), (x+(10 if x > 500 else -10), y+330)], 30, col("#7A4A2E"))
    c.move_to(x0+26, y-44); c.line_to(x1-26, y-44); c.line_to(x1+10, y+34); c.line_to(x0-10, y+34); c.close_path(); g.f(col("#FBF1DC"), 7)
    n = 14; pts = [(x0-14, y+32)]
    for i in range(n): xa = x0-14+(x1-x0+28)*(i+1)/n; c.new_sub_path()
    c.move_to(x0-12, y+32); 
    for i in range(n): xa = x0-12+(x1-x0+24)*i/n; xb = x0-12+(x1-x0+24)*(i+1)/n; c.curve_to(xa+4, y+100, xb-4, y+100, xb, y+32)
    c.close_path(); g.f(col("#E8705E"), 6)
    if True:
        for i, x in enumerate(np.linspace(x0+90, x1-90, 4)):
            g.el(x, y-8, 54, 15); g.f((1, 1, 1), 5); g.el(x, y-10, 32, 8); g.f(col("#DCE7EE"))
        x = (x0+x1)/2; g.path([(x-52, y-20), (x-64, y-78), (x, y-104), (x+64, y-78), (x+52, y-20)]); g.f(col("#B9713B"), 6)
        for dx, dy in ((-34, -72), (0, -88), (30, -66), (-10, -56), (40, -84)): g.el(x+dx, y+dy, 7, 6); g.f(col("#F2C46B"))
        for dx in (-150, 165):
            b = 1+.12*math.sin(t*11+dx); glow(c, x+dx, y-128, 110, (1, .8, .4), .5); g.rr(x+dx-11, y-104, 22, 86, 5); g.f(col("#FFF7E6"), 5); g.path([(x+dx, y-150*b+0), (x+dx+12, y-122), (x+dx, y-106), (x+dx-12, y-122)]); g.f(col("#FFC54D"), 4)


def lomas(g, y, amp, color, fase=0., base=H+130):
    g.path([(-160, base), (-160, y)]+[(x, y+amp*math.sin(x/190+fase)+amp*.5*math.sin(x/83+fase*2)) for x in range(-60, W+161, 110)]+[(W+170, y), (W+170, base)]); g.f(col(color), 4.5)


def arbol(g, x, y, s=1., copa="#6F9C74", tronco="#8A6248"):
    c = g.c; c.save(); c.translate(x, y); c.scale(s, s); g.line([(0, 0), (-8, -130), (6, -250)], 34, col(tronco)); bol = [(-80, -290, 90), (70, -310, 100), (0, -380, 100), (-10, -260, 80)]
    for a, b, r in bol: g.el(a, b, r+4.5, r+4.5)
    c.set_source_rgb(*INK); c.fill()
    for a, b, r in bol: g.el(a, b, r, r)
    c.set_source_rgb(*col(copa)); c.fill()
    for a, b, r in bol: g.el(a-16, b-24, r*.55, r*.45); g.f(mix(col(copa), (1, .97, .8), .22))
    c.restore()


def casa(g, x, y, w, h, color, techo=None, puerta=True):
    c = g.c; c.rectangle(x, y-h, w, h); g.f(col(color), 4.5)
    if techo: c.move_to(x-22, y-h+4); c.line_to(x+w*.12, y-h-74); c.line_to(x+w*.88, y-h-74); c.line_to(x+w+22, y-h+4); c.close_path(); g.f(col(techo), 4.5)
    else: c.rectangle(x-8, y-h-14, w+16, 22); g.f(mix(col(color), INK, .15), 4.5)
    if puerta: g.rr(x+w*.12, y-170, 84, 176, 40); g.f(col("#9A6B45"), 4.5)
    g.rr(x+w*.62, y-h*.62, 66, 84, 12); g.f(col("#FBE3A8"), 4.5)


def suelo(g, y, a, b): grad(g.c, y, H+130, [a, b], -130, W+260)


def fondo_estatico(g, lugar):
    c = g.c
    if lugar == "desierto": lomas(g, 1130, 60, "#E3B98E", 1); lomas(g, 1230, 40, "#D8A679", 3); lomas(g, 1340, 22, "#E8C79C", 5)
    elif lugar in ("lago", "rio"):
        lomas(g, 1080, 50, "#A9B7B0", 2); grad(c, 1130, 1400, ["#8FB9CB", "#B9D3D2"], -130, W+260); lomas(g, 1370 if lugar == "lago" else 1420, 14, "#E3CDA2", 2)
    elif lugar == "barca": grad(c, 1080, H+130, ["#7F9FC0", "#5C7FA6"], -130, W+260)
    elif lugar == "campo":
        lomas(g, 1080, 60, "#A9C08E", 1); lomas(g, 1200, 40, "#C5C878", 4); lomas(g, 1350, 20, "#9DB878", 2); arbol(g, 950, 1330, 1.1)
    elif lugar == "huerto":
        lomas(g, 1090, 50, "#A9C08E", 2); g.path([(-150, 1360), (-130, 960), (60, 850), (290, 900), (400, 1120), (420, 1360)]); g.f(col("#BBAE9E"), 4.5); g.rr(60, 1090, 200, 290, 98); g.f(col("#5B4A48"), 4.5); g.el(350, 1290, 104, 104); g.f(col("#CFC4B4"), 4.5)
        lomas(g, 1370, 16, "#A8BE86", 1); arbol(g, 900, 1380, 1.25, "#8FA878")
    elif lugar == "pueblo":
        lomas(g, 1060, 60, "#C9B48C", 2)
        for x, y, w, h, q in ((520, 1210, 190, 200, "#F0DFC2"), (700, 1230, 230, 270, "#E8CFA8"), (-60, 1370, 330, 420, "#F3E4CA"), (860, 1370, 330, 380, "#EED9B6")): casa(g, x, y, w, h, q)
        suelo(g, 1362, "#DDC097", "#C9A67C")
    elif lugar == "calle":
        for x, w, h, q, t in ((-110, 300, 560, "#E9A98B", "#A9564A"), (180, 270, 470, "#F2D08F", "#B5714A"), (440, 250, 540, "#9CC3B8", "#7A5A52"), (680, 270, 480, "#EDB7B0", "#A9564A"), (930, 300, 580, "#B7B3DA", "#7A5A82")): casa(g, x, 1350, w, h, q, t)
        suelo(g, 1345, "#CDB9A8", "#A8938A")
    elif lugar == "escuela":
        casa(g, -40, 1350, 1160, 480, "#F4E3BC", "#B5604A", False)
        for x in (60, 230, 780, 950): g.rr(x, 1010, 100, 140, 10); g.f(col("#A9D0DE"), 4.5)
        g.rr(450, 1050, 190, 306, 16); g.f(col("#7FA5B8"), 4.5); g.line([(545, 1060), (545, 1350)], 5, INK, 0); g.rr(400, 930, 290, 74, 14); g.f(col("#FBF8F0"), 4.5); suelo(g, 1345, "#D9CBB4", "#BBA891")
    elif lugar in ("iglesia", "basilica"):
        lomas(g, 1120, 40, "#A9C08E", 1); casa(g, 260, 1350, 560, 430, "#F6EAD2", "#B5714A", False)
        for x in ((300, 640) if lugar == "basilica" else (470,)):
            y0 = 420 if lugar == "basilica" else 560; g.rr(x, y0+120, 140, 1230-y0, 6); g.f(col("#FBF3E2"), 4.5); c.move_to(x-12, y0+124); c.line_to(x+70, y0-70); c.line_to(x+152, y0+124); c.close_path(); g.f(col("#9FB0C2" if lugar == "basilica" else "#B5714A"), 4.5)
            g.line([(x+70, y0-78), (x+70, y0-150)], 9, col("#E2AE4A"), 3); g.line([(x+46, y0-124), (x+94, y0-124)], 9, col("#E2AE4A"), 3); g.rr(x+44, y0+190, 52, 100, 26); g.f(col("#8E7F8E"), 4.5)
        g.rr(456, 1080, 168, 276, 84); g.f(col("#9A6B45"), 4.5); g.line([(540, 1080), (540, 1350)], 5, INK, 0); arbol(g, 80, 1350, .95); arbol(g, 1010, 1350, 1.05); suelo(g, 1345, "#DCCDB0", "#C2AE8E")
    elif lugar in ("cocina", "cenaculo", "aula", "taller", "hospital"):
        pared, piso, vid = {"cocina": ("#F3DDB4", "#C98F6A", "#FFF3CF"), "cenaculo": ("#DDBB92", "#A97C58", "#F6D9A2"), "aula": ("#DDE6CE", "#C9A67C", "#D9EEF3"), "taller": ("#D9B48A", "#A97C58", "#FBE3BE"), "hospital": ("#DCEBE6", "#B9CCC8", "#FBE3BE")}[lugar]
        grad(c, -130, 1350, [pared, pared], -130, W+260); suelo(g, 1345, piso, piso); c.rectangle(-130, 1318, W+260, 30); g.f(mix(col(pared), INK, .25), 4.5)
        if lugar == "cenaculo":
            for x in (90, 690): g.rr(x, 520, 300, 560, 148); g.f(col(vid), 4.5)
        elif lugar == "aula": g.rr(110, 560, 860, 460, 14); g.f(col("#4F7A66"), 14, col("#A97C58")); [g.line([(170, 660+i*80), (170+q, 660+i*80)], 7, (.9, .95, .88), 0) for i, q in enumerate((420, 560, 300, 480))]
        else:
            g.rr(620, 540, 340, 430, 12); g.f(col(vid), 4.5); g.line([(790, 540), (790, 970)], 9, col("#FBF8F0"), 3); g.line([(620, 755), (960, 755)], 9, col("#FBF8F0"), 3); g.line([(80, 740), (480, 740)], 20, col("#A97C58"), 4)
            for i, q in enumerate(("#D9573F", "#EBC05F", "#7FA5B8", "#7FA07A")): g.rr(110+i*92, 650, 62, 80, 14); g.f(col(q), 4.5)
    elif lugar == "tienda":
        grad(c, -130, 1350, ["#F6E7CC", "#F0DAB8"], -130, W+260); suelo(g, 1345, "#C99B72", "#A97C58"); c.rectangle(-130, 1318, W+260, 30); g.f(col("#C9A67C"), 4.5)
        for y in (560, 860):
            g.line([(40, y), (1040, y)], 14, col("#8A5A3C"), 4)
            for i, q in enumerate(("#D9573F", "#FFFFFF", "#EBC05F", "#5F82A8", "#7FA07A", "#1C1C20", "#EE9FA8", "#8E6AA5")):
                x = 100+i*126; g.line([(x, y), (x, y+34)], 5, INK, 0); c.save(); c.translate(x, y+126); c.scale(.62, .95); g.path([(-34, -92), (-70, -78), (-128, -20), (-92, 18), (-74, 2), (-74, 96), (74, 96), (74, 2), (92, 18), (128, -20), (70, -78), (34, -92), (0, -74)]); g.f(col(q), 4.5); c.restore()
    else:  # patio
        lomas(g, 1040, 60, "#8E88B4", 2); casa(g, -130, 1350, 520, 640, "#E9A07C", "#A9564A", False); g.rr(70, 900, 180, 456, 88); g.f(col("#FBDF9C"), 4.5); g.rr(300, 900, 74, 110, 12); g.f(col("#FBE9BC"), 4.5)
        arbol(g, 970, 1350, 1.35); [(g.el(x, y, 14, 16), g.f(col("#F2C84F"), 4)) for x, y in ((880, 940), (970, 860), (1050, 960), (930, 1010))]; suelo(g, 1345, "#C48A7E", "#9C6A6C")


def nube(g, x, y, s):
    c = g.c; c.save(); c.translate(x, y); c.scale(s, s)
    for a, b, r in ((-90, 12, 44), (-36, -18, 60), (36, -22, 66), (96, 10, 46), (0, 20, 60)): g.el(a, b, r, r*.82)
    c.set_source_rgba(1, .95, .9, .8); c.fill(); c.restore()


_grano = np.random.default_rng(3).integers(0, 26, (H, W), dtype=np.uint8)
_papel = bytearray(np.pad(_grano, ((0, 0), (0, C.ImageSurface.format_stride_for_width(C.FORMAT_A8, W)-W))).tobytes())
PAPEL = C.ImageSurface(C.FORMAT_A8, W, H, _papel, C.ImageSurface.format_stride_for_width(C.FORMAT_A8, W))


class Set:
    """Fondo de una historia: lo fijo se dibuja una vez y lo que se mueve, en cada cuadro."""
    def __init__(s, lugar, cielo):
        s.lugar, s.cielo = lugar, cielo; s.fijo = C.ImageSurface(C.FORMAT_ARGB32, W+240, H+240); c = C.Context(s.fijo); c.translate(120, 120); fondo_estatico(G(c), lugar)
        s.arriba = C.ImageSurface(C.FORMAT_ARGB32, W+240, H+240); c = C.Context(s.arriba); c.translate(120, 120); grad(c, -120, 1350, CIELOS[cielo], -120, W+240)
        if cielo in ("atardecer", "amanecer"): glow(c, 540, 1080, 620, (1, .97, .82), .8); g = G(c); g.el(540, 1080, 170, 170); g.f((1, .985, .92))

    def pintar(s, g, t, dx=0, luces=True):
        c = g.c; c.set_source_surface(s.arriba, -120+dx*.4, -120); c.paint()
        if s.cielo == "noche": estrellas(g, t)
        else:
            for i, (x, y, k) in enumerate(((160, 520, 1.), (820, 420, 1.25), (480, 700, .8), (1000, 800, .9))): nube(g, x+dx*.5+t*(7+3*i), y, k)
        c.set_source_surface(s.fijo, -120+dx, -120); c.paint()
        if s.lugar in ("lago", "rio", "barca"):
            for i in range(14): x, y = (i*173+t*22) % (W+200)-100, 1165+(i*37) % (190 if s.lugar != "barca" else 700); c.move_to(x, y); c.curve_to(x+22, y-9, x+48, y+9, x+74, y); c.set_source_rgba(1, 1, .95, .55); c.set_line_width(5); c.set_line_cap(C.LINE_CAP_ROUND); c.stroke()
        if luces and s.cielo == "noche" and s.lugar in ("patio", "calle", "escuela"): guirnalda(g, t, 560, 80)


# ---------- Objetos ----------
def objeto(g, que, x, y, t, s=1., estampa=None):
    c = g.c; c.save(); c.translate(x, y); c.scale(s, s); mad, osc = col("#B98352"), col("#8A5A3C")
    if que == "cruz": c.rotate(.12); g.line([(0, 140), (0, -520)], 46, mad); g.line([(-170, -330), (170, -330)], 46, mad)
    elif que == "pesebre":
        for q in (-1, 1): g.line([(q*110, 10), (q*70, 130)], 18, osc); g.line([(q*70, 10), (q*110, 130)], 18, osc)
        for q in range(-130, 140, 22): g.line([(q*.8, 0), (q*1.1, -44-(q % 3)*8)], 7, col("#EBC05F"), 0)
        g.el(0, -34, 92, 40); g.f((1, .98, .93), 4.5); g.el(62, -52, 32, 32); g.f(col("#EFC1A0"), 4.5); c.move_to(52, -48); c.curve_to(57, -43, 62, -43, 66, -48); c.move_to(72, -48); c.curve_to(76, -43, 81, -43, 84, -48); c.set_source_rgb(*INK); c.set_line_width(3.5); c.stroke(); glow(c, 40, -50, 210, (1, .92, .6), .5); g.rr(-140, -8, 280, 40, 10); g.f(mad, 4.5)
    elif que == "pozo":
        for q in (-1, 1): g.line([(q*130, 0), (q*130, -300)], 22, osc)
        c.move_to(-190, -280); c.line_to(0, -400); c.line_to(190, -280); c.close_path(); g.f(col("#B5714A"), 4.5); g.line([(0, -300), (0, -110)], 6, INK, 0); g.rr(-34, -120, 68, 66, 8); g.f(mad, 4.5); g.rr(-165, -20, 330, 170, 26); g.f(col("#CFC4B4"), 4.5); g.el(0, -20, 165, 34); g.f(col("#7F9FB0"), 4.5)
        for a, b in ((-90, 40), (10, 60), (90, 30), (-40, 100), (70, 108)): g.rr(a-32, b-18, 64, 34, 12); c.set_source_rgba(*INK, .35); c.set_line_width(3.5); c.stroke()
    elif que == "fogata":
        glow(c, 0, -40, 330, (1, .72, .35), .55); g.line([(-80, 20), (70, -10)], 26, osc); g.line([(80, 20), (-70, -10)], 26, osc)
        for q, cc in ((1., "#EE7B4A"), (.62, "#F8C255"), (.32, "#FFF0B8")): v = 14*math.sin(t*9)*q; g.path([(0, 0), (-62*q, -40*q), (-40*q+v, -110*q), (v*1.5, -190*q-12*math.sin(t*13)), (44*q+v, -100*q), (62*q, -36*q)]); g.f(col(cc), 4 if q == 1 else 0)
    elif que == "cordero":
        for q in (-44, 40): g.line([(q, 40), (q, 88)], 13, col("#6B5148"))
        for a, b, r in ((-50, 0, 44), (0, -22, 50), (48, 0, 44), (0, 20, 50)): g.el(a, b, r+4, r+4); 
        c.set_source_rgb(*INK); c.fill()
        for a, b, r in ((-50, 0, 44), (0, -22, 50), (48, 0, 44), (0, 20, 50)): g.el(a, b, r, r)
        c.set_source_rgb(1, .98, .93); c.fill(); g.el(92, -28, 32, 38, -.2); g.f(col("#D9B79C"), 4.5); g.el(98, -34, 5, 7); g.f(INK)
    elif que == "paloma":
        v = math.sin(t*7)*34; c.translate(0, 14*math.sin(t*2)); glow(c, 0, 0, 260, (1, .96, .75), .7)
        for q in (-1, 1): g.path([(q*12, -10), (q*90, -70-v), (q*170, -60-v*1.4), (q*120, -4), (q*50, 26)]); g.f((1, 1, 1), 4.5)
        g.path([(0, -40), (24, -10), (18, 40), (44, 90), (0, 78), (-44, 90), (-18, 40), (-24, -10)]); g.f((1, 1, 1), 4.5); g.el(0, -44, 21, 22); g.f((1, 1, 1), 4.5); g.path([(-5, -34), (5, -34), (0, -20)]); g.f(col("#EBA94F")); g.el(-8, -46, 3, 3); g.el(8, -46, 3, 3); g.f(INK)
    elif que == "llamas":
        for i in range(5): a = 14*math.sin(t*3+i); q = -320+i*160; glow(c, q, a, 100, (1, .8, .4), .55); g.path([(q, 40+a), (q-24, 4+a), (q-6, -50+a+6*math.sin(t*9+i)), (q+24, 2+a)]); g.f(col("#F2A23F"), 4)
    elif que == "barca": 
        c.rotate(.03*math.sin(t*1.5)); g.line([(0, -20), (0, -560)], 18, osc); g.path([(14, -540), (150, -400), (210, -150), (14, -130)]); g.f(col("#F6EAD2"), 4.5)
    elif que == "bombo": g.el(0, 0, 112, 112); g.f(col("#D9573F"), 5); g.el(0, 0, 90, 90); g.f(col("#FBF3E2"), 5); g.el(0, 0, 30, 30); g.f(col("#EBC05F"), 4); g.line([(60, -60-20*math.sin(t*6)**2), (150, -150)], 14, mad)
    elif que == "libro": g.path([(0, -16), (-64, -40), (-108, -26), (-108, 44), (-60, 34), (0, 54), (60, 34), (108, 44), (108, -26), (64, -40)]); g.f((1, .98, .92), 4.5); g.line([(0, -12), (0, 48)], 4, INK, 0)
    elif que == "carta": c.rotate(-.08); g.rr(-80, -56, 160, 112, 8); g.f((1, .98, .92), 4.5); c.move_to(-78, -52); c.line_to(0, 14); c.line_to(78, -52); c.set_source_rgb(*INK); c.set_line_width(4); c.stroke(); g.el(0, 10, 16, 16); g.f(col("#D9573F"), 4)
    elif que == "flores":
        for a, b, cc in ((-40, -50, "#EE8E93"), (0, -84, "#FBF3E2"), (42, -48, "#EBC05F"), (4, -36, "#D96C8A")):
            g.line([(0, 70), (a, b)], 7, col("#6F9C74"), 0)
            for k in range(6): g.el(a+20*math.cos(k*1.047), b+20*math.sin(k*1.047), 14, 14)
            g.f(col(cc), 3.5); g.el(a, b, 11, 11); g.f(col("#B5714A"))
    elif que == "espiga":
        for q in (-.25, 0, .25):
            c.save(); c.translate(0, 80); c.rotate(q+.03*math.sin(t*2)); g.line([(0, 0), (0, -210)], 6, col("#D9A441"), 0)
            for i in range(5):
                for z in (-1, 1): g.el(z*13, -110-i*24, 8, 15, z*.5)
            g.f(col("#EBC05F"), 3); c.restore()
    elif que == "pan": g.path([(-78, 24), (-86, -26), (0, -58), (86, -26), (78, 24)]); g.f(col("#D09A5C"), 4.5); [g.line([(q, -36), (q+10, -8)], 8, col("#F3D9A6"), 0) for q in (-36, 0, 34)]
    elif que == "olla":
        for i in (-1, 0, 1): c.move_to(i*44, -120); c.curve_to(i*44-24, -160, i*44+24, -190, i*44+10*math.sin(t*2+i), -240); c.set_source_rgba(1, 1, 1, .55); c.set_line_width(9); c.set_line_cap(C.LINE_CAP_ROUND); c.stroke()
        g.rr(-130, -96, 260, 170, 34); g.f(col("#7F8C99"), 5); g.el(0, -94, 134, 24); g.f(col("#D98A4B"), 5); g.line([(50, -96), (110, -260)], 16, mad)
    elif que == "mate": g.path([(-34, -30), (-46, 20), (-24, 58), (24, 58), (46, 20), (34, -30)]); g.f(col("#9A6B45"), 4.5); g.el(0, -30, 34, 10); g.f(col("#7FA07A"), 4.5); g.line([(8, -32), (34, -104)], 7, (.85, .85, .88), 3)
    elif que == "guitarra": c.rotate(-.9); g.rr(-14, -300, 28, 230, 6); g.f(osc, 4.5); g.path([(0, -90), (-56, -66), (-46, -14), (-84, 40), (-50, 112), (0, 122), (50, 112), (84, 40), (46, -14), (56, -66)]); g.f(col("#D59A55"), 4.5); g.el(0, 20, 26, 26); g.f(osc, 4)
    elif que == "vela": glow(c, 0, -80, 180, (1, .85, .45), .7); g.rr(-15, -50, 30, 110, 6); g.f((1, .98, .92), 4.5); g.path([(0, -52), (-13, -72), (0+3*math.sin(t*9), -108), (13, -72)]); g.f(col("#F8B94A"), 4)
    elif que == "jarra": g.path([(-34, -90), (-30, -60), (-66, 0), (-46, 80), (46, 80), (66, 0), (30, -60), (34, -90)]); g.f(col("#C9825A"), 4.5); g.line([(38, -70), (84, -40), (62, 10)], 10, col("#C9825A"))
    elif que == "bici":
        for q in (-120, 120): g.el(q, 40, 86, 86); c.set_source_rgb(*INK); c.set_line_width(9); c.stroke(); [g.line([(q, 40), (q+80*math.cos(k*.785+t*0), 40+80*math.sin(k*.785))], 3, (.6, .6, .62), 0) for k in range(8)]
        for a in (((-120, 40), (-40, -90)), ((-40, -90), (80, -90)), ((-40, -90), (0, 40)), ((0, 40), (80, -90)), ((-120, 40), (0, 40)), ((120, 40), (74, -140))): g.line(list(a), 13, col("#4F86B5"), 3)
        g.line([(-74, -112), (-10, -112)], 18, osc); g.line([(40, -150), (100, -140)], 12, INK, 0)
    elif que == "barrilete": c.translate(30*math.sin(t*1.3), 18*math.sin(t*2)); c.rotate(.25+.08*math.sin(t*1.7)); g.path([(0, -130), (84, -10), (0, 150), (-84, -10)]); [c.new_path()]; c.move_to(0, -130); c.line_to(84, -10); c.line_to(0, 150); c.line_to(-84, -10); c.close_path(); g.f(col("#EE7B5A"), 5); c.move_to(0, -130); c.line_to(84, -10); c.line_to(-84, -10); c.close_path(); g.f(col("#F2C84F"), 4); g.line([(0, 150), (30*math.sin(t*3), 230), (-20, 320)], 6, INK, 0)
    elif que == "mochila": g.rr(-76, -100, 152, 190, 54); g.f(col("#5F9BC8"), 5); g.rr(-54, 0, 108, 70, 20); g.f(col("#8DC0E0"), 4.5); g.rr(-30, -126, 60, 40, 18); c.set_source_rgb(*INK); c.set_line_width(8); c.stroke(); g.path([(0, 54), (-22, 30), (-12, 14), (0, 24), (12, 14), (22, 30)]); g.f(col("#D9573F"))
    elif que == "taza": g.rr(-40, -40, 80, 84, 14); g.f((1, 1, 1), 4.5); g.el(50, 0, 20, 24); c.set_source_rgb(*INK); c.set_line_width(7); c.stroke(); g.el(0, 2, 21, 21); g.f(col("#EE9FA8"), 3.5)
    elif que == "foto": c.rotate(.08); g.rr(-76, -86, 152, 172, 6); g.f((1, 1, 1), 4.5); g.rr(-60, -70, 120, 106, 4); g.f(col("#A9D0DE")); [(g.el(q, 6, 15, 17), g.f(col(z)), g.rr(q-20, 18, 40, 18, 6), g.f(col(w))) for q, z, w in ((-34, "#D99A6C", "#D9573F"), (0, "#EFC1A0", "#EBC05F"), (34, "#8A5638", "#7FA07A"))]
    elif que == "remera":
        g.path([(-34, -92), (-70, -78), (-128, -20), (-92, 18), (-74, 2), (-74, 96), (74, 96), (74, 2), (92, 18), (128, -20), (70, -78), (34, -92), (0, -74)]); g.f((1, 1, 1), 4.5)
        if estampa: c.translate(-50, -52); c.scale(100/estampa.get_width(), 100/estampa.get_width()); c.set_source_surface(estampa); c.paint()
    elif que == "silla": silla(g, 0, 0, 1.)
    elif que == "paño": c.rotate(.05*math.sin(t*2)); g.path([(-84, -50), (0, -40), (84, -50), (92, 70), (30, 84), (-20, 72), (-90, 80)]); g.f((1, .99, .95), 4.5)
    elif que == "oveja_perdida": objeto(g, "cordero", 0, 0, t); [g.line([(q, 90), (q+40, 20)], 9, osc, 3) for q in (-120, 80)]
    elif que == "palangana": g.path([(-110, -20), (-80, 50), (80, 50), (110, -20)]); g.f(col("#B9BEC6"), 4.5); g.el(0, -20, 110, 24); g.f(col("#A9D0DE"), 4.5)
    elif que == "birrete": c.move_to(0, -60); c.line_to(120, -10); c.line_to(0, 40); c.line_to(-120, -10); c.close_path(); g.f(col("#33303E"), 4.5); g.path([(-60, 20), (-60, 66), (0, 86), (60, 66), (60, 20), (0, 42)]); g.f(col("#4A4658"), 4.5); g.line([(0, -10), (96, 6), (96, 70)], 6, col("#EBC05F"), 0)
    c.restore()


EN_MANO = {"remera", "libro", "carta", "flores", "espiga", "pan", "mate", "guitarra", "vela", "jarra", "bombo", "taza", "foto", "paño", "mochila", "cordero", "birrete"}
CONFETI = [(_r.uniform(0, W), _r.uniform(0, H), _r.uniform(90, 200), _r.choice(("#EE7B5A", "#F2C84F", "#7FA5B8", "#EE9FA8", "#8E6AA5"))) for _ in range(70)]


def confeti(g, t):
    for x, y, v, q in CONFETI: g.c.save(); g.c.translate(x+18*math.sin(t*2+y), (y+v*t) % H); g.c.rotate(t*3+x); g.rr(-10, -6, 20, 12, 3); g.f(col(q)); g.c.restore()


FUEGOS = ((-.2, 270, 560, 170, "#F2C84F"), (.3, 820, 500, 190, "#EE8E7A"), (.9, 540, 420, 160, "#FBF3E2"), (1.5, 220, 480, 150, "#8FCAD0"), (2.0, 860, 600, 160, "#F2C84F"))


def fiesta(g, t, e):
    if e.get("fuegos"): [fuego(g, t, *a) for a in FUEGOS]


# ---------- Tomas ----------
def reposo(t, f=0): return (-108+3*math.sin(t*1.7+f), 262), (108-3*math.sin(t*1.7+f), 262)


def toma_inicio(g, t, D, e, zoom=1.2, y0=1070, desde=0):
    """e: set, p1, p2, quien ('1', '2' o '12'), pose, objeto. `desde` arranca el movimiento más adelante."""
    c = g.c; c.save(); camara(c, zoom+.16*ease(t/D), 540, y0); t += desde*D; e["set"].pintar(g, t); fiesta(g, t, e)
    que, pose = e["objeto"], e["pose"]; solo = len(e["quien"]) == 1; barca = que == "barca"
    if que and que not in EN_MANO: objeto(g, que, 540 if barca else 770, {"paloma": 620, "barrilete": 560, "llamas": 700, "barca": 1420}.get(que, 1420), t)
    for i, q in enumerate(e["quien"]):
        p = ELENCO[e["p"+q]]; giro = .6 if i == 0 else -.6; x = (400 if que and que not in EN_MANO and not barca else 540) if solo else (365, 715)[i]; y = 1050; paso = 0; inc = .05*math.sin(t*1.3+i); m = reposo(t, i); mira = giro; animo = .6
        if pose == "camina": u = ease(t/(D*.95)); x += -190*(1-u); y += 7*math.sin(t*5)**2; paso = t*5; m = (-100, 250+18*math.sin(t*5)), (104, 250-18*math.sin(t*5))
        elif pose == "reza": m = (-12, 176), (14, 176); inc += .14; mira = .1; animo = .8
        elif pose == "triste": inc += .17; mira = .3; animo = -.7
        elif pose == "señala" and i == 0: m = m[0], (190, 90+8*math.sin(t*2)); animo = 1.
        elif pose == "arrodilla" and i == 0: y += 190; paso = None; inc += .1
        if que in EN_MANO and i == 0: m = (-40, 206), (46, 206); inc += .1
        if barca: y = 1190; paso = None
        s = 1.12 if solo else 1.; c.save(); g.el(x, y+(505 if paso is not None else 320)*s*p.get("alto", 1), 150*s, 22); c.set_source_rgba(*INK, .18 if not barca else 0); c.fill(); c.restore()
        if p.get("alto"): y += 190
        pie(g, p, x, y, s, t, 0, mira, animo, giro, m, paso, inc, fase=i*1.4)
        if que in EN_MANO and i == 0: objeto(g, que, x+4, y+196*s*p.get("alto", 1), t, 1.35 if que == "remera" else .95, e["estampas"][1 % len(e["estampas"])])
    if barca: g.path([(130, 1400), (960, 1400), (1010, 1340), (880, 1640), (240, 1640), (80, 1340)]); g.f(col("#B07A50"), 5); g.line([(110, 1420), (980, 1420)], 12, col("#8A5A3C"), 3)
    if e.get("confeti"): confeti(g, t)
    c.restore()


def toma_presenta(g, t, D, e):
    """Los dos personajes, de cuerpo entero: para el inicio del relato."""
    toma_inicio(g, t, D, dict(e, quien="12", pose="quieto", objeto="", set=e.get("set_final", e["set"])), 1.04, 1060)
    if "rotulos" in e:
        g.c.save(); camara(g.c, 1.04+.16*ease(t/D), 540, 1060)
        for i, q in enumerate("12"): cartel(g, e["rotulos"][i], (365, 715)[i], 1050-330+(300 if ELENCO[e["p"+q]].get("alto") else 0)-40*bool(ELENCO[e["p"+q]].get("gorro") or ELENCO[e["p"+q]]["est"] == "rodete"), t-.35-.45*i)
        g.c.restore()


def cartel(g, s, x, y, t):
    """El nombre de un personaje, que aparece con un saltito."""
    k = spring(t/.7)
    if k > 0: g.c.save(); g.c.translate(x, y); g.c.scale(k, k); g.c.set_source_surface(s, -s.get_width()/2, -s.get_height()/2); g.c.paint(); g.c.restore()


def toma_nudo(g, t, D, e): toma_inicio(g, t, D, e, 1.4, 1040, 1)


def toma_dialogo(g, t, D, e, q, boca):
    c = g.c; lado = 1 if q == "1" else -1; p = ELENCO[e["p"+q]]; c.save(); camara(c, 1.5+.12*ease(t/D), 540-lado*20, 960); e["set"].pintar(g, t, -lado*110, False); c.restore()
    m = boca(t); hab = ease((t-.2)/.7); chico = p.get("alto", 1); c.save(); camara(c, 1+.10*ease(t/D), 540, 1000)
    manos = (None, (104, 236-84*hab+7*math.sin(t*2.6)*hab)) if lado > 0 else ((-104, 236-60*hab+7*math.sin(t*2.4)*hab), None)
    mira = lado*(.8-.7*ease((t-.9)/.5)*(q == "2"))
    pie(g, p, 540, 1120, 2.45/chico, t, m, mira, .5+.5*hab, lado*.5, manos, None, lado*(.035*math.sin(t*1.9)+.03*m), largo=460, fase=lado)
    if "rotulos" in e: cartel(g, e["rotulos"][int(q)-1], 540, 470-60*bool(p.get("gorro") or p["est"] == "rodete"), t-.15)
    c.restore()


def toma_adelanto(g, t, D, e): toma_final(g, t, D, e, 1.55, 1010, 2)


def toma_cierre(g, t, D, e): toma_final(g, t, D, e, 1.4, 1060, 1)


def toma_final(g, t, D, e, zoom=1.22, y0=1130, desde=0):
    c = g.c; f = e["final"]; c.save(); camara(c, zoom+.16*ease(t/D), 540, y0); t += desde*D; (e["set_final"] if "set_final" in e else e["set"]).pintar(g, t); fiesta(g, t, e); a, b = ELENCO[e["p1"]], ELENCO[e["p2"]]; que = e["objeto"]
    if que in ("cruz", "pozo", "paloma", "llamas"): objeto(g, que, 540, {"paloma": 560, "llamas": 660, "cruz": 1330}.get(que, 1470), t)
    u = ease(t/1.1); alt = lambda p: 170 if p.get("alto") else 0
    if f == "abrazo":
        xa, xb = 330+75*u, 750-75*u; mb = .10*u
        dibujos = [lambda: pie(g, b, xb, 1050+alt(b), 1.08, t, 0, -.7, 1.1, -.6, ((-150*u-20, 150-20*u), (108, 262)), 0, -mb+.02*math.sin(t*1.6), fase=1),
                   lambda: pie(g, a, xa, 1060+alt(a), 1.08, t, 0, .7, 1.1, .6, ((-108, 262), (108+44*u, 262-196*u)), 0, mb+.02*math.sin(t*1.6))]
        for d in (reversed(dibujos) if a.get("alas") else dibujos): d()
    elif f == "caminan":
        for i, p in enumerate((b, a)): pie(g, p, 690-300*i+60*u, 1050+alt(p)+6*math.sin(t*5+i)**2, 1.06, t, 0, .6 if i else -.4, 1.1, .4, ((-100, 250+16*math.sin(t*5+i)), (100, 250-16*math.sin(t*5+i))), t*5+i, .03*math.sin(t*2+i), fase=i)
    elif f == "rodillas":
        pie(g, a, 700, 1010+alt(a), 1.1, t, 0, -.5, 1., -.5, ((-120-30*u, 230-60*u), (108, 262)), 0, .04, fase=1); pie(g, b, 360, 1240+alt(b), 1.1, t, 0, .5, .9, .5, ((-12, 176), (14, 176)), None, -.06*u)
    elif f == "festejan":
        for i, p in enumerate((a, b)): s = -1 if i == 0 else 1; al = 10*math.sin(t*4+i)**2; pie(g, p, 380+320*i, 1050+alt(p)-al, 1.08, t, .35, -.4*s, 1.3, -.3*s, ((-112-100*u*(i == 0), 262-405*u*(i == 0)+10*math.sin(t*5)), (112+100*u*(i == 1), 262-405*u*(i == 1)+10*math.sin(t*5))), 0, .04*math.sin(t*3+i), fase=i)
    else:  # mesa
        pie(g, a, 330, 1050+alt(a)*.6, 1.08, t, .15, .5, 1.1, .5, ((-70, 250), (120+20*u, 236-70*u)), None, .03*math.sin(t*2)); pie(g, b, 750, 1050+alt(b)*.6, 1.08, t, 0, -.5, 1.2, -.5, ((-80, 240), (70, 250)), None, .03*math.sin(t*2+1), fase=1); mesa(g, 90, 990, 1330, t)
    delante = {"oveja_perdida": "cordero"}.get(que, que)
    if delante in ("cordero", "pesebre", "fogata"): objeto(g, delante, 540, 1560, t)
    if e.get("confeti"): confeti(g, t)
    c.restore()


def toma_grupo(g, t, D, e):
    c = g.c; c.save(); camara(c, 1.09-.05*ease(t/D), 540, 1120); e["set_grupo"].pintar(g, t); fiesta(g, t, e)
    for i, x in enumerate((130, 400, 680, 950)):
        s = ease((t+.35-.06*i)/.6); lado = {0: ((-196, -160+12*math.sin(t*5)), None), 3: (None, (196, -160+12*math.sin(t*5+1)))}.get(i)
        pie(g, GRUPO[i], x, 1130+500*(1-s)-5*math.sin(t*3+i)**2, .94, t, .3+.15*math.sin(t*3+i), 0, 1.2, .15*math.sin(i*2), lado, None, .035*math.sin(t*2+i), e["estampas"][i % len(e["estampas"])], i*.9, largo=600)
    for i, x in enumerate((190, 540, 890)):
        s = ease((t+.28-.08*i)/.6); pie(g, GRUPO[4+i], x, 1440+600*(1-s)-5*math.sin(t*3+i+1)**2, 1.22, t, .3+.15*math.sin(t*3.3+i*2), 0, 1.25, 0, ((-128, 320), (128, 320)), None, .03*math.sin(t*2.2+i*2), e["estampas"][(4+i) % len(e["estampas"])], i*1.3+.5, largo=640)
    if e.get("confeti"): confeti(g, t)
    c.restore()


def superficie(im):
    im = im.convert("RGBA"); a = np.asarray(im).astype(np.uint16); al = a[..., 3:]; rgb = (a[..., :3]*al//255).astype(np.uint8)
    buf = bytearray(np.dstack([rgb[..., 2], rgb[..., 1], rgb[..., 0], al[..., 0].astype(np.uint8)]).tobytes()); return C.ImageSurface(C.FORMAT_ARGB32, im.width, im.height, buf, im.width*4)


def pieza(g, s, x, y, kx, ky, dx=0, dy=0, rot=0):
    c = g.c
    if kx <= 0 or ky <= 0: return
    c.save(); c.translate(x+dx, y+dy); c.rotate(rot); c.scale(kx, ky); c.translate(-x, -y); c.set_source_surface(s); c.get_source().set_filter(C.FILTER_GOOD); c.paint(); c.restore()


def toma_placa(g, t, D, e):
    """Las prendas entran con rebote, la del frente gira y cambia de color, y el llamado a comprar late."""
    c = g.c; c.set_source_rgb(*col("#F4EDE0")); c.paint(); p = e["placa"]; producto = len(p) == 7
    glow(c, 540, 860, 620, (1, .86, .6), .55*ease(t/.6))
    if producto: k = spring((t-.05)/.8); pieza(g, p[0], 540, 768, k*(1+.012*t), k*(1+.012*t))
    else:
        for i, x, lado in ((0, 238, -1), (1, 842, 1)): k = spring((t-.05-.12*i)/.9); pieza(g, p[i], x, 580, 1, 1, lado*620*(1-k), 8*math.sin(t*2.2+i*2), lado*(.5*(1-k)+.03*math.sin(t*1.8+i)))
        q = max(0, t-1.5)/.95; n = int(q); u = clamp((q-n)/.42)  # un giro cada 0,95 s
        frente = (p[2], *p[7:]); k = spring((t-.3)/.9)
        pieza(g, frente[(n+(u > .5)) % 3] if q else frente[0], 540, 888, k*max(.02, abs(math.cos(math.pi*u))) if q else k, k, 0, 260*(1-k)+7*math.sin(t*2.6))
    textos_placa(g, t, p[3:7])


def textos_placa(g, t, textos):
    for i in range(4):
        k = spring((t-.55-.14*i)/.7); y = (1318, 1405, 1470, 1525)[i]
        if i == 0 and t > 1.6: k *= 1+.045*math.sin((t-1.6)*6.5)
        pieza(g, textos[i], 540, y, k, k)


def tomas(e, bocas=None):
    b = bocas or [lambda t: .45]*10
    return [toma_inicio, toma_adelanto, toma_presenta, toma_nudo, lambda g, t, D, e: toma_dialogo(g, t, D, e, "1", b[4]), lambda g, t, D, e: toma_dialogo(g, t, D, e, "2", b[5]),
            toma_final, toma_cierre, toma_placa if e["producto"] else toma_grupo, toma_placa]  # si el producto no es una prenda, se muestra su foto en vez del grupo


def cuadro(e, lista, i, t, D):
    s = C.ImageSurface(C.FORMAT_RGB24, W, H); c = C.Context(s); lista[i](G(c), t, D, e)
    if lista[i] is not toma_placa and e.get("papel", True): c.set_source_rgba(*INK, .9); c.mask_surface(PAPEL, 0, 0)
    return s


def fotos(e, tomas=tomas):
    """Las imágenes del carrusel, sin texto."""
    from PIL import Image
    res = []; lista = tomas(e)
    for i, t in enumerate((1.6, 1.2, 2.2, 1.2, .8, .8, 1.6, 1.2, 1.2, 1.4)): s = cuadro(e, lista, i, t, 2.6); res.append(Image.frombuffer("RGB", (W, H), bytes(s.get_data()), "raw", "BGRX", s.get_stride(), 1))
    return res


def video(e, lista, capas, duracion, destino):
    """capas: por toma, None o [(segundo, texto, y)]; se ve el último que ya empezó. Devuelve el segundo en que arranca cada toma."""
    st = [0]
    for d in duracion[:-1]: st.append(st[-1]+d-FUNDIDO)
    n = round((st[-1]+duracion[-1])*FPS)
    if "precalcular" in e: e["precalcular"]([(i, k/FPS-st[i], duracion[i]) for k in range(n) for i in range(len(lista)) if 0 <= k/FPS-st[i] < duracion[i]])
    pr = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "20", "-maxrate", "4M", "-bufsize", "8M", "-g", "60", "-preset", "veryfast", "-pix_fmt", "yuv420p", str(destino)], stdin=subprocess.PIPE)
    for k in range(n):
        T = k/FPS; s = C.ImageSurface(C.FORMAT_RGB24, W, H); c = C.Context(s)
        for i in range(len(lista)):
            t = T-st[i]
            if not 0 <= t < duracion[i]: continue
            a = 1 if i == 0 else ease(t/FUNDIDO); c.set_source_surface(cuadro(e, lista, i, t, duracion[i])); c.paint_with_alpha(a)
            if capas[i] and t >= capas[i][0][0]: _, dibujo, y = [q for q in capas[i] if q[0] <= t][-1]; c.set_source_surface(dibujo, 0, y); c.paint_with_alpha(a)
        pr.stdin.write(bytes(s.get_data()))
    pr.stdin.close()
    if pr.wait(): raise SystemExit("ffmpeg no pudo armar el video.")
    return st
