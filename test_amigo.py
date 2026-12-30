import amigo
import fandom


def test_hay_guion_para_cada_tema():
    assert set(amigo.GUIONES) == set(fandom.TEMAS)
    for t, (lugar, cuatro, remate) in amigo.GUIONES.items():
        assert lugar in amigo.LUGARES and len(cuatro) == 4 and len(remate) == 2 and all(len(f) == 4 for f in cuatro), t
        assert len(amigo.guion(t, [{"tema": t}])[1]) == len(amigo.ESCENAS)
