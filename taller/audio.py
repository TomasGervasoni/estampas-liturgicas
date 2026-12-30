"""Ambiente, efectos y voces según episodio.json. Uso: audio.py CARPETA"""
from tiempos import *
from scipy.signal import butter, sosfilt
R = np.random.default_rng(E["numero"]); M = int(DUR*HZ)+HZ; t = np.arange(M)/HZ
def tt(d): return np.arange(int(d*HZ))/HZ
def fil(x, a, b=None): return sosfilt(butter(2, [a, b] if b else a, "band" if b else "low", fs=HZ, output="sos"), x)
def pon(x, s, g=1.): i = max(0, int(s*HZ)); x = x[:max(0, M-i)]; fx[i:i+len(x)] += x*g
def ruido(d): return R.normal(0, 1, int(d*HZ))
def sen(f, d, dec, fase=0): q = tt(d); return np.sin(2*np.pi*f*q+fase)*np.exp(-q*dec)
def curva(c): return np.interp(t, [ref(a) for a, _ in c], [b for _, b in c])
fx = np.zeros(M); ll = R.normal(0, 1, M); k = curva(E.get("lluvia", [[0, .1]])); amb = (fil(ll, 900, 7500)*.075+fil(ll, 300)*.09)*k+fil(ll, 420)*.09*(1-k)
z = curva(E.get("tension", [[0, .03]]))*(t < CARTEL); amb += z*(np.sin(2*np.pi*55*t)+.7*np.sin(2*np.pi*58.3*t)+.5*np.sin(2*np.pi*82.6*t)*np.sin(2*np.pi*.4*t)+.25*np.sin(2*np.pi*110.7*t))
def trueno(s, h, g): pon(fil(ruido(2.6), 160)*np.exp(-tt(2.6)*1.5)*(1+.6*np.sin(tt(2.6)*23)), s, .75*g)
def pasos(s, h, g):
    while s < h: pon(fil(ruido(.09), 200, 1400)*np.exp(-tt(.09)*55), s, .16*g); pon(sen(72, .12, 30), s, .2*g); s += .42
def persiana(s, h, g):
    for n in range(26): pon(fil(ruido(.06), 700, 5200)*np.exp(-tt(.06)*70)+.25*sen(310+n*9, .06, 60), s+n*.048, .28*g)
def vapor(s, h, g): pon(fil(ruido(1.1), 2200, 9000)*np.exp(-tt(1.1)*3.5)*np.minimum(1, tt(1.1)*30), s, .16*g)
def pitido(s, h, g): pon(sen(1480, .09, 20), s, .07*g)
def latidos(s, h, g):
    a = .85
    while s < h: [pon(np.sin(2*np.pi*(46*tt(.24)+3*(1-np.exp(-tt(.24)*30))))*np.exp(-tt(.24)*17), s+d, b*g) for d, b in ((0, .5), (.17, .33))]; s += a; a = max(.5, a*.94)
def portazo(s, h, g): q = tt(1.7); pon(np.tanh(4*np.sin(2*np.pi*(38*q+5*(1-np.exp(-q*25))))*np.exp(-q*4))*.7+fil(ruido(1.7), 300, 4000)*np.exp(-q*11)*1.3+.22*sen(187, 1.7, 5)+.16*sen(263, 1.7, 6), s, .8*g)
def golpe(s, h, g): q = tt(.9); pon(np.tanh(3*np.sin(2*np.pi*(44*q+4*(1-np.exp(-q*28))))*np.exp(-q*6))*.7+fil(ruido(.9), 250, 2500)*np.exp(-q*24), s, .6*g)
def bisagra(s, h, g): q = tt(.8); pon(.5*np.sin(2*np.pi*(240*q+130*q*q)+3*np.sin(2*np.pi*31*q))*np.sin(np.pi*q/.8)**.7, s, .1*g)
def cuerdas(s, h, g): q = tt(max(.3, h-s)); u = q/q[-1]; pon(sum(np.sin(2*np.pi*(f*q*(1+.05*u))+a) for f, a in ((311, 0), (329, 1), (466, 2), (494, 3), (698, 4)))*u**1.8*.2, s, .42*g)
def tictac(s, h, g):
    n = 0
    while s < h: pon(fil(ruido(.03), 1800, 6500)*np.exp(-tt(.03)*160)+.4*sen(2100 if n % 2 else 1700, .03, 130), s, .3*g); s += .5; n += 1
def apagon(s, h, g): q = tt(.9); pon(np.sin(2*np.pi*(210*q-95*q*q))*np.exp(-q*3), s, .3*g); pon(fil(ruido(.05), 1500, 7000)*np.exp(-tt(.05)*90), s, .5*g)
def tela(s, h, g): pon(fil(ruido(.45), 700, 4200)*np.sin(np.pi*tt(.45)/.45)**2, s, .12*g)
def susto(s, h, g): q = tt(1.3); pon(sum(np.sin(2*np.pi*f*q) for f in (233, 247, 349, 370, 523))*.16*np.exp(-q*2.6), s, .7*g); golpe(s, h, .7*g)
def timbre(s, h, g): [pon((sen(980, .4, 5)+sen(1240, .4, 5))*(np.sin(2*np.pi*20*tt(.4)) > 0), s+a, .07*g) for a in (0, .55)]
for e in E.get("sonidos", []): s = ref(e["en"]); globals()[e["tipo"]](s, ref(e["hasta"]) if "hasta" in e else s+1, e.get("vol", 1))
q = tt(1.9); pon(np.tanh(3*np.sin(2*np.pi*(33*q+6*(1-np.exp(-q*20)))))*np.exp(-q*2.2), CARTEL, .75)
voz, baja = np.zeros(M), np.ones(M)
for n, l in enumerate(V):
    x = l["x"].astype(float)
    if {l["q"], n} & set(E.get("telefono", [])): x = .45*x+.75*fil(x, 320, 3600)  # del otro lado del teléfono, sin deformar la voz
    x *= .15/np.sqrt(np.mean(x[np.abs(x) > .015]**2)); i = int(l["t"]*HZ); voz[i:i+len(x)] += x*1.15; baja[int((l["t"]-.05)*HZ):int(l["f"]*HZ)] = .62
m = (amb*np.convolve(baja, np.ones(4000)/4000, "same")+fx*.62+voz)[:int(DUR*HZ)]; m[-int(.4*HZ):] *= np.linspace(1, 0, int(.4*HZ)); sf.write(f"{C}/mezcla.wav", np.tanh(m*1.1)[:, None].repeat(2, 1), HZ)
