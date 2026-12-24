from datetime import date

import publicar as p
from contenido import HISTORIAS, PERSONAJES


def test_fechas():
    c = p.campanias(2027)
    assert c["bautismo"][1] == date(2027, 1, 10)
    assert c["cuaresma"][:2] == (date(2027, 1, 16), date(2027, 2, 10))
    assert c["pascua"][1] == date(2027, 3, 28)
    assert c["pentecostes"][1] == date(2027, 5, 16)
    assert p.campanias(2028)["adviento"][1] == date(2027, 11, 28)
    assert p.campanias(2023)["adviento"][1] == date(2022, 11, 27)  # 25/12 domingo
    assert [p.pascua(y) for y in (2024, 2025, 2026)] == [date(2024, 3, 31), date(2025, 4, 20), date(2026, 4, 5)]


def test_plan():
    for y in range(2027, 2047):
        agenda, pas = p.plan(y), p.pascua(y)
        assert {t for t, _ in agenda.values()} == set(HISTORIAS)
        # con tres campañas a la vez, ninguna queda afuera
        assert {t for d, (t, _) in agenda.items() if date(y - 1, 12, 16) <= d <= date(y - 1, 12, 24)} >= {"adviento"}
        for d, (t, _) in agenda.items():
            ini, _, fin = p.campanias(y)[t]
            assert ini <= d <= fin
            if 0 < (pas - d).days <= 7:
                assert t == "cuaresma"
        assert not [d for d in agenda if pas + p.timedelta(49) < d < date(y, 11, 1)]


def test_contenido():
    for t, hs in HISTORIAS.items():
        assert list((p.RAIZ / "disenos" / t).glob("*.png"))
        for h in hs:
            assert len(h) == 10 and h[4] in PERSONAJES and h[6] in PERSONAJES
            assert len(set(p.voces(h[4], h[6]))) == 3 or "f" in {PERSONAJES[h[4]][0], PERSONAJES[h[6]][0]}
            assert p.voces(h[4], h[6])[1] != p.voces(h[4], h[6])[2] or PERSONAJES[h[4]][0] == "f"
            assert len(p.epigrafe(date(2027, 2, 2), t, h)) <= 2200


def test_festividades():
    dias = [d for d, (t, _) in p.plan(2027).items() if t == "anio-nuevo"]
    assert dias == [date(2026, 12, 27), date(2026, 12, 29), date(2026, 12, 31)]
    texto = p.epigrafe(dias[-1], "anio-nuevo", HISTORIAS["anio-nuevo"][0])
    assert "Falta 1 día para el Año Nuevo (1 de enero)" in texto and "tomando pedidos" not in texto


def test_ciclo():
    h = HISTORIAS["cuaresma"][0]
    assert "Mc 1, 12-15 · Año litúrgico B" in p.epigrafe(date(2027, 2, 2), "cuaresma", h)
    assert "Faltan 8 días" in p.epigrafe(date(2027, 2, 2), "cuaresma", h)
    assert "Año litúrgico C" in p.epigrafe(date(2027, 12, 1), "adviento", HISTORIAS["adviento"][0])
