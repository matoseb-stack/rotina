"""Pareamento da tela do PS5 pela página. Rode com: python3 -m unittest -v teste_parear"""
import os
import stat
import tempfile
import unittest
from unittest import mock

import telematos
from banco import Banco

CONTA = "AQIDBAUGBwg="
VOLTA = "https://remoteplay.dl.playstation.net/remoteplay/redirect?code=abc"
FALSA_CONTA = f"""#!/bin/sh
echo 'https://login.exemplo/?a=1'
read x
case "$x" in *code=abc*) echo 'Código da sua conta:'; echo '{CONTA}';; *) echo 'O código vale poucos minutos: tente de novo.' >&2; exit 1;; esac
"""
FALSA_TELA = """#!/bin/sh
echo "$@" > "$XDG_DATA_HOME/args"
[ "$4" = 12345678 ] || { echo 'Não pareou.' >&2; exit 1; }
mkdir -p "$XDG_DATA_HOME/tela-ps5"; echo "$2" > "$XDG_DATA_HOME/tela-ps5/chaves"
"""


class Parear(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        for nome, texto in (("tela-ps5", FALSA_TELA), ("tela-ps5-conta", FALSA_CONTA)):
            arquivo = os.path.join(d.name, nome + ".sh")
            with open(arquivo, "w", encoding="utf-8") as f:
                f.write(texto)
            os.chmod(arquivo, stat.S_IRWXU)
        for m in (mock.patch.object(telematos, "achar_tela", lambda: os.path.join(d.name, "tela-ps5.sh")),
                  mock.patch.object(telematos, "achar_conta", lambda: os.path.join(d.name, "tela-ps5-conta.sh")),
                  mock.patch.object(telematos, "DADOS", d.name), mock.patch.dict(os.environ, {"XDG_DATA_HOME": d.name})):
            m.start()
            self.addCleanup(m.stop)
        self.banco = Banco(":memory:")
        self.app = telematos.App(self.banco, porta_local=0, porta_f1=0, mudo=True)
        self.addCleanup(self.fechar)

    def fechar(self):
        self.app.fechar()
        for f in (self.app.gt7, self.app.f1):
            f.parar.set()
            f.join()
        self.banco.fechar()

    def test_do_login_ao_pareamento(self):
        self.assertEqual(self.app.entrada_psn(), {"endereco": "https://login.exemplo/?a=1", "confirmada": False})
        with self.assertRaisesRegex(ValueError, "parear"):
            self.app.abrir_tela()
        with self.assertRaisesRegex(ValueError, "conta"):
            self.app.parear("192.168.0.50", "12345678")
        self.app.confirmar_conta(f" {VOLTA} ")
        with self.assertRaisesRegex(ValueError, "Não pareou"):
            self.app.parear("192.168.0.50", "00000000")
        self.app.parear("192.168.0.50", "12345678")       # a conta continua valendo para outro número
        with open(os.path.join(self.dir, "args"), encoding="utf-8") as f:
            self.assertEqual(f.read().split(), ["parear", "192.168.0.50", CONTA, "12345678"])
        e = self.app.estado()
        self.assertEqual((e["pareado"], e["ip"]), ("192.168.0.50", "192.168.0.50"))
        self.assertIsNone(self.app.conta_psn)
        self.assertNotIn(CONTA, str(e))

    def test_recusa_o_que_nao_serve(self):
        for ruim in ("", "https://outro.site/?code=abc", VOLTA + "\nx"):
            with self.assertRaisesRegex(ValueError, "redirect"):
                self.app.confirmar_conta(ruim)
        with self.assertRaisesRegex(ValueError, "poucos minutos"):
            self.app.confirmar_conta(VOLTA.replace("abc", "velho"))
        self.app.conta_psn = CONTA
        for ip, pin in (("--ip", "12345678"), ("192.168.0.50", "1234"), ("192.168.0.50", "--detalh")):
            with self.assertRaises(ValueError):
                self.app.parear(ip, pin)
        self.assertFalse(os.path.exists(os.path.join(self.dir, "args")))


if __name__ == "__main__":
    unittest.main()
