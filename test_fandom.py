from PIL import Image

import fandom


def test_estampas_entran_en_todas_las_maquetas():
    for m, (remera, *_) in fandom.MAQUETAS.items():
        arte = fandom.estampa(Image.effect_noise((896, 1120), 90).convert("RGB"), "EXTINTO PERO CON ONDA", "dinos", remera)
        assert fandom.imprimir(arte, m).size == (1080, 1350)


def test_temas_completos_y_fuentes():
    for t, (_, fuente, colores, _, _, estampas) in fandom.TEMAS.items():
        assert len(estampas) == 8 and len(colores) == 2 and (fandom.cine.RAIZ / f"fuentes/{fuente}.ttf").exists(), t
