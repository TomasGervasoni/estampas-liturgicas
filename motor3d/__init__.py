"""Dibuja las tomas en 3D con three.js dentro de Chrome, sin placa de video. Reemplaza a los dibujos planos de animacion.py."""
import base64
import functools
import http.server
import io
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cairocffi as C
from PIL import Image
from playwright.sync_api import sync_playwright

import animacion

RAIZ = Path(__file__).resolve().parent.parent
TOMAS = ["inicio", "adelanto", "presenta", "nudo", "dialogo1", "dialogo2", "final", "cierre", "grupo", "placa"]


class Servidor(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


class Motor:
    """`with Motor(datos, w, h) as m`: m.cuadro(toma, t, duración, boca) devuelve la imagen. Con varios Chrome a la vez, `precalcular` hace todos los cuadros de un reel."""
    def __init__(self, datos, w=720, h=1280, chromes=1, aa=True):
        self.datos, self.n, self.aa, self.hechos = dict(datos, w=w, h=h), chromes, aa, {}

    def __enter__(self):
        self.web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Servidor, directory=RAIZ))
        threading.Thread(target=self.web.serve_forever, daemon=True).start()
        self.local = threading.local()  # playwright exige que cada hilo use su propio navegador
        self.abiertos = []
        self.hilos = ThreadPoolExecutor(self.n)
        return self

    def __exit__(self, *_):
        def cerrar():
            self.barrera.wait()
            if getattr(self.local, "chrome", None):
                self.local.chrome.close()
                self.local.pw.stop()
        self.barrera = threading.Barrier(self.n)
        list(self.hilos.map(lambda _: cerrar(), range(self.n)))
        self.hilos.shutdown()
        self.web.shutdown()

    def _pagina(self):
        if not getattr(self.local, "pag", None):
            self.local.pw = sync_playwright().start()
            self.local.chrome = self.local.pw.chromium.launch(channel="chrome", args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
            pag = self.local.chrome.new_page()
            pag.set_default_timeout(120000)
            pag.goto(f"http://127.0.0.1:{self.web.server_port}/motor3d/index.html{'?aa' if self.aa else ''}")
            pag.wait_for_function("window.listo")
            pag.evaluate("d => montar(JSON.parse(d))", json.dumps(self.datos))
            self.local.pag = pag
        return self.local.pag

    def _jpg(self, i, t, d, boca):
        return base64.b64decode(self._pagina().evaluate("a => cuadro(...a)", [i, t, d, float(boca)]).split(",", 1)[1])

    def precalcular(self, pedidos):
        """pedidos: [(toma, t, duración, boca)]"""
        futuros = {(i, round(t, 4)): self.hilos.submit(self._jpg, i, t, d, b) for i, t, d, b in pedidos}
        self.hechos = {k: f.result() for k, f in futuros.items()}

    def cuadro(self, i, t, d, boca=0):
        return Image.open(io.BytesIO(self.hechos.pop((i, round(t, 4)), None) or self.hilos.submit(self._jpg, i, t, d, boca).result())).convert("RGB")


def url(im):
    b = io.BytesIO()
    im.save(b, format="PNG")
    return "data:image/png;base64," + base64.b64encode(b.getvalue()).decode()


def datos(escena, nombres, estampas, remera, buzo, foto=None):
    """Lo que necesita escenas.js para armar una historia."""
    chicas = [url(x.resize((512, max(1, 512 * x.height // x.width)), Image.LANCZOS)) for x in estampas]
    d = {k: escena[k] for k in ("quien", "pose", "objeto", "final", "fuegos")}
    return d | {"set": [escena["set"].lugar, escena["set"].cielo], "set_final": [escena["set_final"].lugar, escena["set_final"].cielo] if "set_final" in escena else None,
                "set_grupo": [escena["set_grupo"].lugar, escena["set_grupo"].cielo], "p1": animacion.ELENCO[escena["p1"]], "p2": animacion.ELENCO[escena["p2"]],
                "nombres": nombres, "grupo": animacion.GRUPO, "estampas": chicas, "frente": 3 if len(chicas) > 3 else 0, "remera": remera, "buzo": buzo,
                "foto": url(foto) if foto else None, "tomas": TOMAS[:8] + ["placa" if foto else "grupo", "placa"]}


def tomas(motor, escena, bocas=None):
    """Una función de dibujo por toma, como las que usa animacion.video."""
    def boca(i, t):
        return bocas[i](t) if bocas and bocas[i] else .45 if i in (4, 5) and not bocas else 0

    def hacer(i):
        def f(g, t, D, e):
            im = motor.cuadro(i, t, D, boca(i, t))
            s = C.ImageSurface.create_for_data(bytearray(im.convert("RGBA").tobytes("raw", "BGRA")), C.FORMAT_RGB24, *im.size)
            g.c.save(); g.c.scale(animacion.W / im.width, animacion.H / im.height); g.c.set_source_surface(s); g.c.get_source().set_filter(C.FILTER_GOOD); g.c.paint(); g.c.restore()
            if i == len(TOMAS) - 1:
                animacion.textos_placa(g, t, escena["textos3d"])
        return f
    escena["precalcular"] = lambda pedidos: motor.precalcular([(i, t, d, boca(i, t)) for i, t, d in pedidos])
    return [hacer(i) for i in range(len(TOMAS))]
