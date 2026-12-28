"""De voces/voz-NN.wav a tiempos.json: cuándo habla cada uno, palabra por palabra. Uso: tiempos.py CARPETA"""
import sys, json, glob, numpy as np, soundfile as sf
from scipy.signal import resample_poly
FPS, HZ, C = 30, 48000, sys.argv[1]
E = json.load(open(f"{C}/episodio.json", encoding="utf-8")); arch = sorted(glob.glob(f"{C}/voces/voz-*.wav")); V, t = [], 0
assert not arch or len(arch) == len(E["cortes"]), "la cantidad de voces no coincide con las frases"
for i, k in enumerate(E["cortes"]):
    q, _, s = k["dice"]
    if arch: x, h = sf.read(arch[i]); x = resample_poly(x, HZ, h).astype(np.float32); n = np.flatnonzero(np.abs(x) > .015); x = x[max(0, n[0]-1200):n[-1]+3600]
    else: x = (.2*np.abs(np.sin(np.arange(int(len(s)*.075*HZ))/HZ*18))).astype(np.float32)  # sin voces todavía: duración estimada, para ver los planos
    x = x*.15/np.sqrt(np.mean(x[np.abs(x) > .015]**2)); t += k.get("pausa", .2); j = HZ//FPS
    e = np.sqrt(np.array([np.mean(x[a:a+j]**2) for a in range(0, len(x), j)])); e /= np.percentile(e, 92); cu = np.cumsum(e > .15)/max(1, (e > .15).sum()); L = len(s.replace(" ", "")); a, tp, pal = 0, [], s.split()
    for w in pal: tp.append(round(t+np.searchsorted(cu, a/L)/FPS, 3)); a += len(w)
    gr, g = [], []
    for z, w in enumerate(pal):
        if g and (len(" ".join(pal[y] for y in g+[z])) > 21 or pal[g[-1]][-1] in ".?!"): gr.append(g); g = []
        g.append(z)
    V.append(dict(q=q, x=x, t=round(t, 3), f=round(t+len(x)/HZ, 3), e=[round(float(z), 3) for z in e], pal=pal, tp=tp, gr=gr+[g])); t = V[-1]["f"]
CARTEL = V[-1]["f"]+E.get("cola", 1.6); DUR = CARTEL+(3.2 if E.get("opciones") else 1.6)
def ref(r): return r if isinstance(r, (int, float)) else (V[r["linea"]]["f"] if r.get("fin") else V[r["linea"]]["tp"][min(r["palabra"], len(V[r["linea"]]["tp"])-1)] if "palabra" in r else V[r["linea"]]["t"])+r.get("mas", 0)
if __name__ == "__main__":
    json.dump({"dur": DUR, "cartel": CARTEL, "lineas": [{k: v for k, v in l.items() if k != "x"} for l in V]}, open(f"{C}/tiempos.json", "w")); print("dura", round(DUR, 1), "cartel", round(CARTEL, 1), "frases", [l["t"] for l in V])
