from PIL import Image

import fandom


def test_estampas_entran_en_todas_las_maquetas():
    for m, (remera, *_) in fandom.MAQUETAS.items():
        arte = fandom.estampa(Image.effect_noise((896, 1120), 90).convert("RGB"), "EXTINTO PERO CON ONDA", "dinos", remera)
        assert fandom.imprimir(arte, m).size == (1080, 1350)


def test_temas_completos_y_fuentes():
    for t, (_, fuente, colores, _, _, estampas) in fandom.TEMAS.items():
        assert len(estampas) == 8 and len(colores) == 2 and (fandom.cine.RAIZ / f"fuentes/{fuente}.ttf").exists(), t


def test_perros_una_vez_por_semana():
    historial = [{"tema": "gatos", "fecha": "2026-12-29"}, {"tema": "perros", "fecha": "2026-12-30"}]
    salen = []
    for dia in range(1, 29):
        hoy = f"2027-01-{dia:02d}"
        salen.append(fandom.elegir(historial, hoy))
        historial.append({"tema": salen[-1], "fecha": hoy})
    assert [i + 1 for i, t in enumerate(salen) if t == "perros"] == [6, 13, 20, 27]
    assert len(set(salen[:14])) == 13  # los otros doce rotan sin repetirse
