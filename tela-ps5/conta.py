#!/usr/bin/env python3
"""Descobre o código da sua conta PSN, que o PS5 exige no pareamento.

O login acontece no site da Sony, no seu navegador. Este programa não vê sua senha e não grava nada.
Baseado em scripts/psn-account-id.py do chiaki-ng (AGPL-3.0).
"""
import base64
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

# Identificação pública do aplicativo oficial PS Remote Play para Windows.
CLIENTE = "ba495a24-818c-472b-b12d-ff231c1b5745"
SEGREDO = "mvaiZkRsAsI1IBkY"
RETORNO = "https://remoteplay.dl.playstation.net/remoteplay/redirect"
OAUTH = "https://auth.api.sonyentertainmentnetwork.com/2.0/oauth/"
LOGIN = (
    OAUTH + "authorize?service_entity=urn:service-entity:psn&response_type=code&client_id=" + CLIENTE
    + "&redirect_uri=" + RETORNO + "&scope=psn:clientapp&request_locale=pt_BR&ui=pr&service_logo=ps"
    "&layout_type=popup&smcid=remoteplay&prompt=always&PlatformPrivacyWs1=minimal&"
)


def extrair_codigo(endereco):
    consulta = urllib.parse.urlparse(endereco.strip()).query
    return urllib.parse.parse_qs(consulta).get("code", [""])[0]


def codificar(user_id):
    return base64.b64encode(int(user_id).to_bytes(8, "little")).decode()


def pedir(url, corpo=None):
    senha = base64.b64encode(f"{CLIENTE}:{SEGREDO}".encode()).decode()
    pedido = urllib.request.Request(url, data=corpo, headers={"Authorization": "Basic " + senha})
    with urllib.request.urlopen(pedido, timeout=20) as resposta:
        return json.load(resposta)


def main():
    print("1. Abra este endereço no navegador e entre com a mesma conta do PS5:\n")
    print(LOGIN)
    print('\n2. Quando aparecer uma página escrita "redirect", copie o endereço dela e cole aqui:')
    codigo = extrair_codigo(input("> "))
    if not codigo:
        sys.exit("Esse endereço não tem o código. Copie o endereço inteiro da página final.")
    corpo = urllib.parse.urlencode(
        {"grant_type": "authorization_code", "code": codigo, "redirect_uri": RETORNO}
    ).encode()
    try:
        token = pedir(OAUTH + "token", corpo)["access_token"]
        conta = pedir(OAUTH + "token/" + urllib.parse.quote(token, safe=""))["user_id"]
    except urllib.error.HTTPError as erro:
        sys.exit(f"A Sony recusou (erro {erro.code}). O código vale poucos minutos: tente de novo.")
    except (urllib.error.URLError, KeyError, ValueError) as erro:
        sys.exit(f"Não consegui falar com a Sony: {erro}")
    print("\nCódigo da sua conta:\n" + codificar(conta))


if __name__ == "__main__":
    main()
