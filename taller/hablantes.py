"""¿Cada personaje suena siempre a la misma persona? Uso: hablantes.py CARPETA"""
import sys, glob, json, numpy as np, soundfile as sf, sherpa_onnx
X = sherpa_onnx.SpeakerEmbeddingExtractor(sherpa_onnx.SpeakerEmbeddingExtractorConfig(model="/tmp/oido/hablante.onnx", num_threads=2))
def huella(f):
    x, h = sf.read(f, dtype="float32"); x = np.tile(x, max(1, int(np.ceil(2.5*h/len(x))))); s = X.create_stream(); s.accept_waveform(h, x); s.input_finished(); v = np.array(X.compute(s)); return v/np.linalg.norm(v)
C = sys.argv[1]; Q = [k["dice"][0] for k in json.load(open(f"{C}/episodio.json", encoding="utf-8"))["cortes"]]; H = [huella(f) for f in sorted(glob.glob(f"{C}/voces/voz-*.wav"))]
centro = {q: sum(h for h, z in zip(H, Q) if z == q) for q in dict.fromkeys(Q)}; mal = 0
for n, (h, q) in enumerate(zip(H, Q)):
    p = {z: float(h@c/np.linalg.norm(c)) for z, c in centro.items()}; ok = p[q] > .5 and all(p[q]-x > .15 for z, x in p.items() if z != q); mal += not ok; print(n, q, {z: round(x, 2) for z, x in p.items()}, "bien" if ok else "<-- REVISAR")
sys.exit(1 if mal else 0)
