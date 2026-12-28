"""Escucha una pista y la pasa a texto, para controlar voces que Claude no puede oír."""
import re, unicodedata, numpy as np, sherpa_onnx
D = "/tmp/oido/sherpa-onnx-whisper-small/small-"
A = sherpa_onnx.OfflineRecognizer.from_whisper(encoder=D+"encoder.int8.onnx", decoder=D+"decoder.int8.onnx", tokens=D+"tokens.txt", language="es", num_threads=2)
def lim(s): return re.sub(r"[^a-z ]", "", unicodedata.normalize("NFD", s.lower()).encode("ascii", "ignore").decode())
def oye(x, h):
    s = A.create_stream(); s.accept_waveform(h, x.astype(np.float32)); A.decode_stream(s); return s.result.text.strip()
def expresion(x, h):
    """Cuánto varía la melodía, en semitonos: menos de 3 suena plano."""
    f = []
    for i in range(0, len(x)-1200, 400):
        w = x[i:i+1200]
        if np.sqrt(np.mean(w**2)) < .04: continue
        c = np.correlate(w, w, "full")[1199:]; a, b = h//450, h//80; f.append(h/(a+np.argmax(c[a:b])))
    return float(np.std(12*np.log2(np.array(f)/np.median(f)).clip(-12, 12))) if len(f) > 4 else 0
