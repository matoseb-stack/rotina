"""Fechar a página encerra o programa. Rode com: python3 -m unittest -v teste_presenca"""
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request

from telematos import Presenca

AQUI = os.path.dirname(os.path.abspath(__file__))


class Contagem(unittest.TestCase):
    def test_espera_a_ultima_pagina(self):
        p = Presenca()
        p.ESPERA = p.ESPERA_CELULAR = 0
        self.assertFalse(p.acabou())          # ninguém abriu ainda
        p.entrar(), p.entrar()
        p.saiu(False)
        self.assertFalse(p.acabou())
        p.saiu(True)
        self.assertTrue(p.acabou())

    def test_recarregar_nao_encerra(self):
        p = Presenca()
        p.entrar(), p.saiu(False)
        self.assertFalse(p.acabou())
        p.ESPERA = 0
        p.entrar()
        self.assertFalse(p.acabou())


class Processo(unittest.TestCase):
    def test_o_programa_termina(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            porta = s.getsockname()[1]
        with tempfile.TemporaryDirectory() as d:
            filho = subprocess.Popen([sys.executable, os.path.join(AQUI, "telematos.py"), "--simular", "--mudo",
                                      "--sem-navegador", "--porta", str(porta)], stdout=subprocess.DEVNULL,
                                     env={**os.environ, "XDG_DATA_HOME": d})
            self.addCleanup(filho.wait)
            self.addCleanup(filho.kill)
            for _ in range(100):
                try:
                    pagina = urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/presenca", timeout=5)
                    break
                except OSError:
                    time.sleep(0.1)
            pagina.readline()
            time.sleep(Presenca.ESPERA + 2)
            self.assertIsNone(filho.poll())   # com a página aberta, segue
            pagina.close()
            self.assertEqual(filho.wait(Presenca.ESPERA + 6), 0)


if __name__ == "__main__":
    unittest.main()
