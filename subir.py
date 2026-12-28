"""Publica un reel ya terminado: python subir.py NOMBRE CARPETA (con video.mp4, texto.txt y, si querés, portada.jpg)."""
import csv
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import publicar

nombre, carpeta = sys.argv[1], Path(sys.argv[2])
assert re.fullmatch(r"[a-z0-9-]+", nombre), "el nombre va en minúsculas, sin espacios"
registro = f"pixel-{nombre}"
if any(f["tiempo"] == registro for f in csv.DictReader(publicar.REGISTRO.open(encoding="utf-8"))):
    raise SystemExit(f"{nombre}: ya se publicó. No se sube de nuevo.")
texto = (carpeta / "texto.txt").read_text(encoding="utf-8").strip()
assert texto and len(texto) <= 2200, "falta el texto o es demasiado largo"
portada = carpeta / "portada.jpg"
media = publicar.publicar("reel", [carpeta / "video.mp4"], texto, portada=publicar.subir_fotos([portada])[0] if portada.exists() else None)
with publicar.REGISTRO.open("a", newline="", encoding="utf-8") as f:
    csv.writer(f).writerow([datetime.now(ZoneInfo("America/Argentina/Cordoba")).date(), registro, "reel", media])
print(f"Publicado: {media}")
episodio = carpeta / "episodio.json"
if episodio.exists() and (opciones := json.loads(episodio.read_text(encoding="utf-8")).get("opciones")):  # serie de El Taller: el público vota cómo sigue
    from taller.votos import comentar
    comentar(nombre.rsplit("-", 1)[1], media, opciones)
print("Link:", publicar.ig("GET", media, fields="permalink")["permalink"])
