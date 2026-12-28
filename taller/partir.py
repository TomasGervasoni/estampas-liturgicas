"""Corta un diálogo grabado de corrido en una pista por frase, comparando lo que se oye con el guion."""
import sys, json, glob, difflib, os, numpy as np, soundfile as sf
from oido import oye, lim, expresion
HUECO = 6
def partir(f, frases):
    x, h = sf.read(f, dtype="float32"); x = x if x.ndim == 1 else x.mean(1); k = h//100
    e = np.sqrt(np.array([np.mean(x[j:j+k]**2) for j in range(0, len(x)-k, k)])); v = e > .04*np.percentile(e, 98)
    seg, i = [], 0
    while i < len(v):  # tramos con voz, unidos si el hueco es menor a 0,09 s
        if v[i]:
            j = i
            while j < len(v) and v[j:j+HUECO].any(): j += 1
            if j-i > 5: seg.append((i, j))
            i = j
        i += 1
    memo = {}
    def pun(a, b, n):
        if (a, b) not in memo: memo[a, b] = lim(oye(np.pad(x[seg[a][0]*k:seg[b][1]*k], (h//4, h//2)), h))
        return difflib.SequenceMatcher(None, memo[a, b], lim(frases[n])).ratio()
    M, N = len(seg), len(frases); B = {(0, 0): (0, None)}
    for n in range(N):
        for a in range(M):
            if (a, n) not in B: continue
            for b in range(a, min(M, a+9)):
                p = B[a, n][0] + pun(a, b, n) - .008*(b-a); c = (b+1, n+1)
                if c not in B or p > B[c][0]: B[c] = (p, a)
    if (M, N) not in B: return None
    r, m = [], M
    for n in range(N, 0, -1): a = B[m, n][1]; r.append((seg[a][0], seg[m-1][1], memo[a, m-1], pun(a, m-1, n-1))); m = a
    r.reverse(); return x, h, k, r, B[M, N][0]/N, len(x)/h
frases = [c["dice"][2] for c in json.load(open(sys.argv[1]))["cortes"]]; mejor = None
for f in sorted(glob.glob(sys.argv[2])):
    q = partir(f, frases)
    if not q: print(f, "no se pudo cortar"); continue
    print("==", os.path.basename(f), f"claridad {q[4]:.2f}, dura {q[5]:.1f} s, expresión {expresion(q[0], q[1]):.1f}")
    for (a, b, t, p), s in zip(q[3], frases): print(f"   {a/100:5.2f}-{b/100:5.2f} {p:.2f} {s} -> {t}")
    if not mejor or q[4] > mejor[4]: mejor, cual = q, f
x, h, k, r, *_ = mejor; os.makedirs(sys.argv[3], exist_ok=True); print("elegida", cual)
for n, (a, b, *_) in enumerate(r): y = x[max(0, a*k-h//33):b*k+h//16].copy(); z = min(len(y)//2, h//100); y[:z] *= np.linspace(0, 1, z); y[-z:] *= np.linspace(1, 0, z); sf.write(f"{sys.argv[3]}/voz-{n:02}.wav", y, h)
