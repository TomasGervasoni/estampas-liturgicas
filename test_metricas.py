from metricas import resumen


def test_resumen():
    reel = {"id": "1", "caption": "Perrito\nmás texto", "media_product_type": "REELS", "permalink": "https://www.instagram.com/reel/1/", "timestamp": "2026-12-24T12:00:00+0000", "total_views_count": 90}
    r = resumen({"username": "town", "followers_count": 5, "media_count": 2, "media": {"data": [reel, {"media_product_type": "FEED"}]}})
    assert r["perfil"] == {"usuario": "town", "seguidores": 5, "publicaciones": 2}
    assert [(x["titulo"], x["vistas"], x["me_gusta"], x["tapa"]) for x in r["reels"]] == [("Perrito", 90, None, None)]
