"""Lê voltas que outros pilotos exportaram: CSV do TeleMatos e arquivos JSON do TRACE e do GT7 Datalogger."""
import csv
import io
import json
import math

from analise import INTEIRAS
from telemetria import MEDIDAS

MAXIMO = 30_000_000   # bytes


def _numeros(linhas):
    saida = []
    for linha in linhas:
        a = tuple(float(v or 0) for v in linha)
        if not all(map(math.isfinite, a)) or abs(a[1]) > 50000 or abs(a[2]) > 50000:
            raise ValueError("o arquivo tem números inválidos")
        if not saida or a[0] > saida[-1][0]:
            saida.append(a)
    return saida


def _do_csv(texto):
    r = csv.DictReader(io.StringIO(texto))
    campos = ("tempo_s", "x_m", "z_m", "velocidade_kmh", "acelerador_pct", "freio_pct", "marcha", "rpm")
    if not r.fieldnames or not set(campos) <= set(r.fieldnames):
        raise ValueError("este CSV não é de uma volta exportada pelo TeleMatos")
    mais = [c for c in MEDIDAS if c in r.fieldnames]
    am = _numeros([x[c] for c in (*campos, *mais)] for x in r)
    if mais:
        def medidas(a):
            d = dict(zip(mais, a[8:]))
            return tuple(None if c not in d else int(d[c]) if c in INTEIRAS else d[c] for c in MEDIDAS)
        am = [a[:8] + (medidas(a),) for a in am]
    return am, am[-1][0] if am else 0, None, None


def _do_trace(d):
    if d.get("incomplete") or d.get("replay"):
        raise ValueError("a volta deste arquivo está incompleta ou veio de um replay")
    campos = ("t", "world_x", "world_z", "speed_kmh", "throttle", "brake", "gear", "rpm")
    if not d["samples"] or "world_x" not in d["samples"][0]:
        raise ValueError("este arquivo não traz o traçado da volta, e sem ele não dá para comparar")
    am = _numeros([x.get(c) for c in campos] for x in d["samples"])
    return am, float(d["lap_time_s"]), d.get("car_display") or d.get("car"), d["samples"][0].get("car_id")


def _do_datalogger(d):
    v = d["lap"]
    s = v["samples"]
    am = _numeros(zip(*(s[c] for c in ("t", "pos_x", "pos_z", "speed", "throttle", "brake", "gear", "rpm"))))
    return am, v["time_ms"] / 1000, v.get("car_name"), v.get("car_id")


def ler(conteudo):
    """Devolve (amostras no formato do separador, tempo em ms, nome do carro ou None, número dele no GT7 ou None)."""
    try:
        texto = conteudo.decode("utf-8-sig")
        if not texto.lstrip().startswith("{"):
            am, tempo, carro, ident = _do_csv(texto)
        else:
            d = json.loads(texto)
            if d.get("format") == "gt7-datalogger-lap":
                am, tempo, carro, ident = _do_datalogger(d)
            elif isinstance(d.get("samples"), list):
                am, tempo, carro, ident = _do_trace(d)
            else:
                raise ValueError("não reconheci o formato deste arquivo")
    except (KeyError, TypeError, AttributeError, UnicodeDecodeError, json.JSONDecodeError, csv.Error) as e:
        raise ValueError("não reconheci o formato deste arquivo") from e
    if len(am) < 100 or not 20 <= tempo <= 1800:
        raise ValueError("o arquivo não tem uma volta inteira")
    dura = am[-1][0] - am[0][0]
    if abs(dura - tempo) > 1.5:
        raise ValueError("os pontos do arquivo não cobrem a volta inteira")
    # Os pedais vêm de 0 a 1 em alguns programas.
    escala = 100 if max(max(a[4], a[5]) for a in am) <= 1 else 1
    ajuste, t0 = tempo / dura, am[0][0]
    return ([((a[0] - t0) * ajuste, a[1], a[2], a[3], min(100, a[4] * escala), min(100, a[5] * escala), int(a[6]), a[7],
              0.0, a[8] if len(a) > 8 else None) for a in am], round(tempo * 1000), str(carro).strip()[:80] if carro else None,
            ident if isinstance(ident, int) and 0 < ident < 1_000_000 else None)
