"""Onde os guias públicos mandam frear em cada pista do GT7: placas e marcos, com o endereço de cada fonte."""
import functools
import json
import os

ARQUIVO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "guias.json")


@functools.lru_cache(maxsize=1)
def _dados():
    with open(ARQUIVO, encoding="utf-8") as f:
        return json.load(f)


def da_pista(nome):
    """{"itens": [{"onde", "marco", "fonte"}], "fontes": [{"nome", "url"}]} ou None. `fonte` é a posição em `fontes`."""
    d = _dados()
    nome = d["iguais"].get(nome, nome)
    g = d["pistas"].get(nome)
    return g and {"itens": [dict(zip(("onde", "marco", "fonte"), i)) for i in g["itens"]],
                  "fontes": [{"nome": d["sites"][s], "url": url} for s, url in g["fontes"]]}


def pistas():
    return [*_dados()["pistas"], *_dados()["iguais"]]
