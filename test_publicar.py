from datetime import date

import animacion
import publicar as p
from contenido import CITAS, ESCENAS, FESTIVIDADES, GANCHOS, HISTORIAS, NOMBRES_PROPIOS, PERSONAJES, PERSONALIZADOS, TENSION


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
            assert len(h[1]) == 3 and all(len(x) <= 110 for x in h[1]), h[0]  # inicio, nudo y desenlace
            assert t in FESTIVIDADES or h[0] in CITAS, h[0]  # lo bíblico siempre lleva su cita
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


def test_voces_de_respaldo(monkeypatch, tmp_path):
    import io, soundfile, numpy as np
    def corte(*_): raise SystemExit("sin cupo")
    def tono(*_):
        b = io.BytesIO(); soundfile.write(b, np.sin(np.arange(9000) / 9) / 2, 24000, format="WAV"); return b.getvalue()
    monkeypatch.setattr(p, "VOCES", tmp_path)
    monkeypatch.setattr(p, "pedir_voz", corte); monkeypatch.setattr(p, "pedir_cloudflare", corte); monkeypatch.setattr(p, "pedir_kokoro", tono)
    frases = [(p.NARRADORA, "a"), (PERSONAJES["Abuela"], "b"), (PERSONAJES["Nieto"], "c"), (p.NARRADORA, "d"), (p.NARRADORA, "e")]
    assert len(p.locutar(frases)) == 5


def test_musica():
    usadas = {p.animo_musica(t, h[0]) for t, hs in HISTORIAS.items() for h in hs}
    assert usadas == {"alegre", "emotiva", "folklore"} and all(any((p.RAIZ / "musica" / u).glob("*.m4a")) for u in usadas)


def test_citas():
    assert p.leer_cita("Lc 1, 26-38") == "Evangelio de San Lucas, capítulo 1, versículos 26 al 38."
    assert all(p.leer_cita(c) for c in CITAS.values())
    assert "📖 Esta historia: Mt 1, 18-24" in p.epigrafe(date(2027, 11, 20), "adviento", HISTORIAS["adviento"][1])


def test_nombres():
    for hs in HISTORIAS.values():
        for h in hs:
            for q in (h[2], h[4]):
                if q in NOMBRES_PROPIOS and q != "Fiel":
                    assert any(n in " ".join(h[1]) for n in NOMBRES_PROPIOS[q]), (h[0], q)


def test_subtitulos():
    import numpy as np
    x = np.r_[np.ones(24000), np.zeros(12000), np.ones(24000)] * np.sin(np.arange(60000) / 9)
    subs = p.subtitulos(x, 24000, "Hola, vengan. Evangelio de San Lucas.", "Hola, vengan.\n(Lc 1, 2)", .3, False)
    tiempos = [q[0] for q in subs]
    assert len(subs) == 3 and tiempos == sorted(tiempos) and tiempos[-1] < 2.8
    uno = p.subtitulos(x, 24000, "Hola, vengan. Evangelio de San Lucas.", "Hola vengan ahora", .3, False, True)
    assert len(uno) == 3  # una palabra por vez: un cuadro por palabra


def test_tension():
    assert set(TENSION) == {h[0] for hs in HISTORIAS.values() for h in hs}
    assert all(len(x) <= 55 for v in TENSION.values() for x in v)
