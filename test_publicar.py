from datetime import date

import animacion
import publicar as p
from contenido import ESCENAS, GANCHOS, HISTORIAS, PERSONAJES, PERSONALIZADOS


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
        assert {t for t, _ in agenda.values()} == set(HISTORIAS) - {"personalizado"}
        for d, (t, _) in agenda.items():
            assert t in p.vigentes(d)
            assert (pas - d).days not in (1, 2)
            if 0 < (pas - d).days <= 7:
                assert t == "cuaresma"
        for t in set(HISTORIAS) - {"personalizado"}:  # toda campaña sale varias veces
            assert sum(x == t for x, _ in agenda.values()) >= 2, (y, t)


def test_contenido():
    dia = {t: d for d, (t, _) in p.plan(2027).items()}
    for t, hs in HISTORIAS.items():
        assert list((p.RAIZ / "disenos" / t).rglob("*.*g"))
        for h in hs:
            assert len(GANCHOS[h[0]]) <= 55
            assert {h[2], h[4]} <= set(PERSONAJES) & set(animacion.ELENCO)
            assert len({p.NARRADORA[0], PERSONAJES[h[2]][0], PERSONAJES[h[4]][0]}) == 3, h[0]  # tres voces distintas
            assert h[0] in ESCENAS
            assert len(p.epigrafe(dia.get(t, date(2026, 12, 24)), t, h)) <= 2200


def test_festividades():
    c = p.campanias(2027)
    esperado = {"anio-nuevo": (1, 1), "carnaval": (2, 9), "corpus-christi": (5, 30), "dia-del-padre": (6, 20),
                "dia-de-la-ninez": (8, 15), "lujan": (10, 2), "dia-de-la-madre": (10, 17)}
    for t, (m, d) in esperado.items():
        assert c[t][1] == date(2027, m, d)
    assert [d for d, (t, _) in p.plan(2027).items() if t == "anio-nuevo"] == [date(2026, 12, 26), date(2026, 12, 29), date(2026, 12, 31)]
    # la preventa de Tradición empieza en octubre, en el año litúrgico anterior
    assert "10 de noviembre" in p.epigrafe(date(2027, 10, 20), "dia-de-la-tradicion", HISTORIAS["dia-de-la-tradicion"][0])
    texto = p.epigrafe(date(2026, 12, 31), "anio-nuevo", HISTORIAS["anio-nuevo"][0])
    assert "Falta 1 día para el Año Nuevo (1 de enero)" in texto and "tomando pedidos" not in texto


def test_ciclo():
    h = HISTORIAS["cuaresma"][0]
    assert "Mc 1, 12-15 · Año litúrgico B" in p.epigrafe(date(2027, 2, 2), "cuaresma", h)
    assert "Faltan 8 días" in p.epigrafe(date(2027, 2, 2), "cuaresma", h)
    assert "Año litúrgico C" in p.epigrafe(date(2027, 12, 1), "adviento", HISTORIAS["adviento"][0])


def test_personalizado_diario():
    hs = HISTORIAS["personalizado"]
    assert {h[0] for h in hs} == set(PERSONALIZADOS)
    assert all(len(list((p.RAIZ / "disenos/personalizado" / f"{i:02d}").glob("*.png"))) >= 5 for i in range(len(hs)))
    dias = [date(2027, 1, 1) + p.timedelta(i) for i in range(200)]
    turnos = [p.turno_personalizado(d) for d in dias]
    assert all(k % len(hs) for k in turnos)  # la de fin de año no sale durante el año
    assert len({(k % len(hs), p.formato("personalizado", k)) for k in turnos[:26]}) == 26  # 26 días sin repetir
    assert p.turno_personalizado(date(2026, 12, 24)) == 0


def test_sin_voces(tmp_path):
    (f, x, hz), = p.sin_voces([(None, "Hola a todos")], tmp_path)
    assert f.exists() and max(p.boca(x, hz, 0)(t / 20) for t in range(20)) > .5
