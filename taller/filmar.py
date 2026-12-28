"""filmar.py CARPETA hoja [seg ...] | tapa SEG | parte N TOTAL"""
import sys, io, base64, subprocess, threading, http.server
from playwright.sync_api import sync_playwright
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(s, *a): pass
S = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q); threading.Thread(target=S.serve_forever, daemon=True).start(); C, que, resto = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3:]
with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"]); g = b.new_page(viewport={"width": 720, "height": 1280})
    g.on("console", lambda m: print("consola:", m.text) if m.type == "error" and "favicon" not in m.text else None); g.on("pageerror", lambda e: print("ERROR", e)); g.goto(f"http://127.0.0.1:{S.server_port}/index.html?c={C}"); g.wait_for_function("window.listo", timeout=60000)
    foto = lambda t, f="cuadro": base64.b64decode(g.evaluate(f"{f}({t})").split(",")[1])
    if que == "tapa":
        from PIL import Image
        Image.open(io.BytesIO(foto(float(resto[0]), "tapa"))).resize((1080, 1920)).save(f"{C}/portada.jpg", quality=92)
    elif que == "hoja":
        from PIL import Image
        ts = [float(x) for x in resto] or [a+(z-a)*k for a, z in g.evaluate("planos") for k in (.12, .88)]+[g.evaluate("D.cartel")+.8]
        f = [Image.open(io.BytesIO(foto(t))).resize((270, 480)) for t in ts]; n = 7; o = Image.new("RGB", (270*n, 480*-(-len(f)//n)))
        for i, im in enumerate(f): o.paste(im, (270*(i % n), 480*(i//n)))
        o.save(f"{C}/hoja.png"); print([round(t, 1) for t in ts])
    else:
        k, m = map(int, resto); N = int(g.evaluate("D.dur")*30)
        q = subprocess.Popen(["ffmpeg","-y","-v","error","-f","mjpeg","-r","30","-i","-","-c:v","libx264","-preset","veryfast","-crf","18","-vf","scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p","-color_primaries","bt709","-color_trc","bt709","-colorspace","bt709","-r","30",f"{C}/p{k}.mp4"], stdin=subprocess.PIPE)
        for i in range(N*k//m, N*(k+1)//m): q.stdin.write(foto(i/30))
        q.stdin.close(); assert q.wait() == 0
    b.close()
