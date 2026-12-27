"""Guarda en instagram.json el perfil y los números de los reels, para el panel de Town. Solo lee: nunca publica ni borra."""
import json, os
from datetime import datetime, timezone

import requests

from contenido import CUENTA_IG

# shortcut: mira las últimas 50 publicaciones, paginar cuando el ranking necesite más
CAMPOS = "username,followers_count,media_count,media.limit(50){caption,media_product_type,permalink,thumbnail_url,timestamp,like_count,total_views_count}"


def resumen(cuenta):
    return {
        "actualizado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "perfil": {"usuario": cuenta["username"], "seguidores": cuenta["followers_count"], "publicaciones": cuenta["media_count"]},
        "reels": [{
            "titulo": (m.get("caption") or "Sin texto").split("\n")[0],
            "link": m["permalink"],
            "tapa": m.get("thumbnail_url"),
            "fecha": m["timestamp"],
            "vistas": m.get("total_views_count"),
            "me_gusta": m.get("like_count"),  # no viene si la cuenta los oculta
        } for m in cuenta["media"]["data"] if m["media_product_type"] == "REELS"],
    }


if __name__ == "__main__":
    r = requests.get(f"https://graph.facebook.com/v26.0/{CUENTA_IG}", params={"fields": CAMPOS},
                     headers={"Authorization": f"Bearer {os.environ['IG_TOKEN']}"}, timeout=60)
    if not r.ok:
        raise SystemExit(f"Instagram {r.status_code}: {r.text[:500]}")
    with open("instagram.json", "w", encoding="utf-8") as f:
        json.dump(resumen(r.json()), f, ensure_ascii=False)
