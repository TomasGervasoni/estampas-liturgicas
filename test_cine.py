import copy

import pytest

import cine


def test_guiones_validos():
    for f in (cine.RAIZ / "guiones").glob("*.json"):
        cine.leer(f.stem)


def test_rechaza_guiones_rotos():
    g = cine.leer("truco")
    for romper in (lambda g: g.update(golpe="no-existe"), lambda g: g["tomas"][0].update(imagen="{nadie}"), lambda g: g["tomas"][0].update(efecto="magia"),
                   lambda g: [t.update(mueve="x") for t in g["tomas"]], lambda g: g["tomas"][0].update(dice=["nadie", "", "hola"])):
        malo = copy.deepcopy(g)
        romper(malo)
        with pytest.raises(AssertionError):
            cine.validar(malo)
