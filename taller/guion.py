"""Gemini escribe la parte que sigue. Uso: guion.py NNN "resultado de la votación" [datos.md] [modelo]. Deja episodio.json, texto.txt y renglon.md en episodios/NNN."""
import json, os, re, sys, time
from pathlib import Path
AQUI = Path(__file__).parent
MODELOS = ("gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite")
FIJOS = ("claro", "acento", "placa", "colores", "venta", "palabra", "ritmo", "formato", "estilo", "look", "musica", "golpe", "tomas")  # la marca no la decide el modelo

def numeros(x):
    if isinstance(x, (int, float)): yield x
    elif isinstance(x, list):
        for y in x: yield from numeros(y)

def errores(e, texto, previos):
    """Lo que el motor no perdona, más las reglas de la guía que se pueden medir."""
    mal, narra = [], len(previos[-1]["gemini"]) == 1
    n = len(e["cortes"]); frases = [c["dice"][2] for c in e["cortes"]]; palabras = sum(len(f.split()) for f in frases)
    if {c["dice"][0] for c in e["cortes"]} - set(e["gemini"]): mal.append("hablan personajes sin voz en gemini")
    if len(e["gemini"]) > 2: mal.append("más de dos voces")
    if narra and not 60 <= palabras <= 115: mal.append(f"{palabras} palabras: van de 60 a 110")
    if not narra and not (8 <= n <= 10 and all(len(f.split()) <= 9 for f in frases)): mal.append("van 8 a 10 frases de 1 a 8 palabras")
    if any(len(o) > 28 for o in e["opciones"].values()) or set(e["opciones"]) != {"a", "b"}: mal.append("opciones a y b de hasta 28 letras")
    def ver(r, donde):
        if isinstance(r, dict) and not (isinstance(r.get("linea"), int) and 0 <= r["linea"] < n): mal.append(f"{donde}: linea {r.get('linea')} no existe, hay de 0 a {n - 1}")
        elif not isinstance(r, (int, float, dict)): mal.append(f"{donde}: momento inválido {r}")
    ver(e["gancho"]["hasta"], "gancho.hasta")
    audio = (AQUI / "audio.py").read_text(encoding="utf-8"); ruidos = set(re.findall(r"^def (\w+)\(s, h, g\)", audio, re.M))
    for s in e.get("sonidos", []):
        ver(s["en"], "sonido"); "hasta" in s and ver(s["hasta"], "sonido hasta")
        if s["tipo"] not in ruidos: mal.append(f"sonido {s['tipo']} no existe: {sorted(ruidos)}")
    for k in ("lluvia", "tension"):
        for a, _ in e.get(k, []): ver(a, k)
    viejos = [p for x in previos for p in x["planos"]]; sets = {p["set"] for p in viejos}
    piezas = set(re.findall(r"pieza\('(\w+)'", (AQUI / "banco.js").read_text())) | {"ram1", "ram2", "ram3", "ram4"} if (AQUI / "banco.js").exists() else set()
    gente = set(re.findall(r"(\w+)", "caro nico hombre yo"))
    if len(e["planos"]) < n: mal.append(f"{len(e['planos'])} planos para {n} frases: va por lo menos uno por frase")
    for i, p in enumerate(e["planos"]):
        d = f"plano {i}"; ver(p["desde"], d)
        if p["set"] not in sets: mal.append(f"{d}: set {p['set']}, solo {sorted(sets)}"); continue
        if set(p.get("actores", {})) - gente: mal.append(f"{d}: actores que no existen {set(p['actores']) - gente}")
        if set(p.get("piezas", {})) - piezas: mal.append(f"{d}: piezas que no existen {set(p['piezas']) - piezas}")
        for k in ("pos", "mira"):  # una cámara fuera de lo ya filmado termina atravesando una pared
            mio = p["camara"][k]; mio = mio if isinstance(mio[0], list) else [mio]
            for eje in range(3):
                usados = [v for q in viejos if q["set"] == p["set"] for v in numeros([(c[eje]) for c in (q["camara"][k] if isinstance(q["camara"][k][0], list) else [q["camara"][k]])])]
                m = .15 if p["set"] in ("banco", "celu") else 1.4
                if not all(min(usados) - m <= c[eje] <= max(usados) + m for c in mio): mal.append(f"{d}: camara.{k} eje {'xyz'[eje]} fuera de [{min(usados)}, {max(usados)}]")
    if len(texto) > 2200: mal.append("texto de más de 2200 caracteres")
    if "herramientas de IA" not in texto: mal.append("al texto le falta la línea de herramientas de IA")
    return mal

def pedir(modelo, charla):
    import requests
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent", headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                      json={"contents": charla, "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 65000}}, timeout=600)
    if not r.ok: raise RuntimeError(f"{r.status_code}: {r.text[:300]}")
    d = r.json(); print(modelo, "tokens", json.dumps({k: v for k, v in d["usageMetadata"].items() if isinstance(v, int)}), flush=True)
    return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"] if not p.get("thought"))

def main(numero, votos, datos=None, solo=None):
    guia = next(AQUI / f for f in ("GUIA.md", "LEEME.md") if (AQUI / f).exists()).read_text(encoding="utf-8")
    hechas = sorted(p for p in (AQUI / "episodios").glob("[0-9][0-9][0-9]/episodio.json") if p.parent.name < numero)[-2:]
    previos = [json.loads(p.read_text(encoding="utf-8")) for p in hechas]; parte = (int(numero) - 1) % 24 + 1
    ejemplos = "\n\n".join(f"### {p.parent.name}/episodio.json\n{json.dumps(e, ensure_ascii=False)}\n### {p.parent.name}/texto.txt\n{(p.parent / 'texto.txt').read_text(encoding='utf-8')}" for p, e in zip(hechas, previos))
    pedido = f"""Sos el guionista y director de esta serie de reels en 3D. Escribí la parte {parte} (carpeta {numero}), completa y lista para filmar.
VOTACIÓN DE LA PARTE ANTERIOR: {votos}

# GUÍA (cumplila entera; los comandos de consola los corre otro programa)
{guia}

# MEMORIA DE LA SERIE
{(AQUI / 'historia.md').read_text(encoding='utf-8')}

# DATOS TÉCNICOS PERMITIDOS (no uses ninguno que no esté acá o en la memoria)
{Path(datos).read_text(encoding='utf-8') if datos else 'Es ficción: no hay datos técnicos.'}

# LAS ÚLTIMAS PARTES, YA APROBADAS (copiá la forma y la calidad de los planos, nunca la historia)
{ejemplos}

Antes de escribir, resolvé los siete puntos de "Por qué se queda, lo guarda y vuelve". No repitas frases ni la misma secuencia de planos de las partes anteriores.
Devolvé solo un JSON: {{"episodio": {{…episodio.json completo, con "numero": {parte}…}}, "texto": "…texto.txt completo…", "historia": "…el renglón para historia.md…"}}"""
    carpeta = AQUI / "episodios" / numero
    for modelo in [solo] if solo else MODELOS:
        charla = [{"role": "user", "parts": [{"text": pedido}]}]
        for intento in range(3):
            try: crudo = pedir(modelo, charla)
            except Exception as x: print(f"::warning::{modelo}: {x}"[:400], flush=True); time.sleep(20); continue
            try:
                r = json.loads(crudo); e = r["episodio"]
                e.update({k: previos[-1][k] for k in FIJOS if k in previos[-1]}, numero=parte)
                if parte > 1: e["titulo"] = previos[-1]["titulo"]
                mal = errores(e, r["texto"], previos)
            except Exception as x: mal = [f"JSON con otra forma: {x!r}"]
            print(modelo, "intento", intento + 1, "errores:", mal or "ninguno", flush=True)
            if not mal:
                carpeta.mkdir(parents=True, exist_ok=True)
                (carpeta / "episodio.json").write_text(json.dumps(e, ensure_ascii=False, indent=1), encoding="utf-8")
                (carpeta / "texto.txt").write_text(r["texto"], encoding="utf-8"); (carpeta / "renglon.md").write_text(r["historia"], encoding="utf-8")
                return print("guion de", modelo)
            charla += [{"role": "model", "parts": [{"text": crudo}]}, {"role": "user", "parts": [{"text": "Corregí solo esto y devolvé el JSON entero otra vez:\n- " + "\n- ".join(mal[:25])}]}]
    raise SystemExit("Error: no salió un guion válido")
if __name__ == "__main__": main(*sys.argv[1:])
