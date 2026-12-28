"""Votación A o B en los comentarios de Instagram: votos.py permisos | leer PARTE. Corre en GitHub Actions."""
import csv, os, sys
from pathlib import Path
REGISTRO = Path(__file__).with_name("votos.csv")
def api(metodo, ruta, **datos):
    import requests
    r = requests.request(metodo, f"https://graph.facebook.com/v26.0/{ruta}", headers={"Authorization": f"Bearer {os.environ['IG_TOKEN']}"}, **{"params" if metodo == "GET" else "data": datos}, timeout=60)
    if not r.ok: raise RuntimeError(f"Instagram {r.status_code}: {r.text[:300]}")
    return r.json()
def gana(a, b):
    """La opción con más likes. Empate: A."""
    return "b" if b > a else "a"
def comentar(parte, media, opciones):
    """Un comentario de la cuenta por opción. Si falla, el reel ya salió y no se toca."""
    ids = []
    for l, icono in (("a", "🅰️"), ("b", "🅱️")):
        try: ids.append(api("POST", f"{media}/comments", message=f"{icono} {opciones[l]}\n❤️ Dale like a este comentario para votarla")["id"])
        except Exception as e: print(f"::warning::no se pudo comentar la opción {l}: {e}"); ids.append("")
    with REGISTRO.open("a", newline="", encoding="utf-8") as f: csv.writer(f).writerow([parte, *ids])
def leer(parte):
    with REGISTRO.open(encoding="utf-8") as f: fila = next((x for x in csv.DictReader(f) if x["parte"] == parte), None)
    if not fila: return print(f"VOTOS {parte}: esa parte no tuvo votación")
    a, b = (api("GET", fila[k], fields="like_count").get("like_count", 0) if fila[k] else 0 for k in ("opcion_a", "opcion_b"))
    print(f"VOTOS {parte}: A {a}, B {b}. Gana {gana(a, b).upper()}")
if __name__ == "__main__":
    if sys.argv[1] == "permisos": print("PERMISOS", ", ".join(p["permission"] for p in api("GET", "me/permissions")["data"] if p["status"] == "granted"))
    else: leer(sys.argv[2])
