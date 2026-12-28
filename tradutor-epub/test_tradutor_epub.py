"""Testes sem internet: python3 -m unittest"""

import tempfile
import unittest
import zipfile
from pathlib import Path

import tradutor_epub as t

CONTAINER = """<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>
<rootfile full-path="OPS/livro.opf"/></rootfiles></container>"""
OPF = """<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf"
 xmlns:dc="http://purl.org/dc/elements/1.1/"><metadata><dc:title>The Sea</dc:title>
<dc:creator>John Baker</dc:creator><dc:language>en-US</dc:language></metadata><manifest>
<item id="a" href="cap%201.xhtml" media-type="application/xhtml+xml"/>
<item id="n" href="toc.ncx" media-type="application/x-dtbncx+xml"/></manifest></package>"""
NCX = """<ncx><docAuthor><text>John Baker</text></docAuthor>
<navMap><text>Chapter One</text></navMap></ncx>"""
CAPITULO = """<?xml version="1.0" encoding="iso-8859-1"?>
<html xml:lang="en"><head><style>p { color: red }</style></head>
<body><p>A caf\u00e9 by the sea.</p><p>Second line.</p></body></html>"""


def traduz(documento, **respostas):
    """Aplica `respostas` (ou maiúsculas) e devolve (documento, fontes pedidas)."""
    fontes = []

    def tr(fonte):
        fontes.append(fonte)
        return respostas.get("r", {}).get(fonte, fonte)

    return t.traduzir_documento(documento, tr), fontes


class Documento(unittest.TestCase):
    def test_sem_traducao_fica_identico(self):
        doc = ('<?xml version="1.0"?>\n<!DOCTYPE html>\n<html><head><title>A b</title></head>'
               '<body class="x">\n <p>One <i>two <b>three</b></i>, four.<br/>\n Five</p>'
               '<!-- not <p>this</p> --><hr/></body></html>')
        self.assertEqual(traduz(doc)[0], doc.replace("<br/>\n Five", "<br/> Five"))

    def test_frase_vai_inteira_com_marcadores(self):
        saida, fontes = traduz(
            '<p>She <em class="k">never</em> left.</p>',
            r={"She <b i=1>never</b> left.": "Ela <b i=1>nunca</b> saiu."})
        self.assertEqual(fontes, ["She <b i=1>never</b> left."])
        self.assertEqual(saida, '<p>Ela <em class="k">nunca</em> saiu.</p>')

    def test_espacos_ao_lado_das_tags(self):
        saida, _ = traduz('<p>See <img src="a"/> and <i>go</i>, now.</p>', r={
            "See <img i=1> and <b i=3>go</b>, now.": "Ver<img i=1> e<b i=3>vá</b> , agora."})
        self.assertEqual(saida, '<p>Ver <img src="a"/> e <i>vá</i>, agora.</p>')

    def test_aspas_curvas(self):
        saida, _ = traduz("<p>“Hallo, <i>you</i>,” he said, “sir.”</p>", r={
            "“Hallo, <b i=1>you</b>,” he said, “sir.”":
                "&quot;Olá, <b i=1>você</b> &quot;, dis\u200bse, \"senhor.\""})
        self.assertEqual(saida, "<p>“Olá, <i>você</i>”, disse, “senhor.”</p>")

    def test_tag_perdida_traduz_por_partes(self):
        saida, _ = traduz("<p>One <i>two</i> three</p>", r={
            "One <b i=1>two</b> three": "Um dois três", "One": "Um", "two": "dois", "three": "três"})
        self.assertEqual(saida, "<p>Um <i>dois</i> três</p>")

    def test_nota_de_rodape_nao_e_alterada(self):
        nota = '<sup><a href="#n">12</a></sup>'
        saida, fontes = traduz(f"<p>First{nota} and last.{nota}</p>")
        self.assertEqual(fontes, ["First<img i=1> and last."])
        self.assertEqual(saida, f"<p>First{nota} and last.{nota}</p>")

    def test_letra_capitular(self):
        saida, fontes = traduz('<p><span class="c">O</span>nce upon a time</p>',
                               r={"Once upon a time": "Era uma vez"})
        self.assertEqual(fontes, ["Once upon a time"])
        self.assertEqual(saida, '<p><span class="c">E</span>ra uma vez</p>')

    def test_nao_traduz(self):
        doc = ("<h1>IV</h1><h1>I.</h1><p>* * *</p><p>12</p><p>http://a.com/b</p>"
               "<pre>if x <b>then</b></pre><script>var a = '<p>';</script>"
               '<p translate="no">Keep <i>me</i></p><p><code>run this</code></p>')
        self.assertEqual(traduz(doc), (doc, []))

    def test_entidades_e_atributos(self):
        saida, _ = traduz('<p lang="en-GB">A &amp; B &lt; C&nbsp;d</p><img alt="A dog"/>',
                          r={"A dog": "Um &quot;cão&quot;"})
        self.assertEqual(saida, '<p lang="pt-BR">A &amp; B &lt; C\u00a0d</p>'
                                '<img alt="Um &quot;cão&quot;"/>')

    def test_marcacao_malformada_nao_quebra(self):
        for doc in ("<p><i>one</b> two</i> three</p>", "<p><i>one</p><p>two</i></p>",
                    "<p><i><b>one</i> two</b></p>", "<pre>open"):
            self.assertEqual(traduz(doc)[0], doc)


class Livro(unittest.TestCase):
    def setUp(self):
        pasta = tempfile.TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.livro = Path(pasta.name) / "sea.epub"
        self.criar()

    def criar(self, **extras):
        with zipfile.ZipFile(self.livro, "w") as z:
            z.writestr("META-INF/container.xml", CONTAINER)
            z.writestr("mimetype", "application/epub+zip")
            z.writestr("OPS/livro.opf", OPF)
            z.writestr("OPS/toc.ncx", NCX)
            z.writestr("OPS/cap 1.xhtml", CAPITULO.encode("latin-1"))
            z.writestr("OPS/capa.jpg", b"\xff\xd8imagem")
            for nome, dados in extras.items():
                z.writestr(nome.replace("__", "/"), dados)

    def test_livro_completo(self):
        original = self.livro.read_bytes()
        saida, recusados = t.traduzir_epub(
            self.livro, tradutor=lambda lote: [x.upper() for x in lote])
        self.assertEqual((saida.name, recusados), ("sea (português).epub", 0))
        with zipfile.ZipFile(saida) as z:
            primeiro = z.infolist()[0]
            self.assertEqual((primeiro.filename, primeiro.compress_type), ("mimetype", 0))
            self.assertEqual(z.read("OPS/capa.jpg"), b"\xff\xd8imagem")
            opf = z.read("OPS/livro.opf").decode()
            ncx = z.read("OPS/toc.ncx").decode()
            cap = z.read("OPS/cap 1.xhtml").decode("utf-8")
        for parte in ("<dc:title>THE SEA<", "John Baker", "<dc:language>pt-BR<"):
            self.assertIn(parte, opf)
        self.assertIn("John Baker", ncx)
        self.assertIn("CHAPTER ONE", ncx)
        for parte in ('encoding="utf-8"', 'xml:lang="pt-BR"', "color: red", "A CAFÉ BY THE SEA."):
            self.assertIn(parte, cap)
        self.assertEqual(self.livro.read_bytes(), original)
        self.assertEqual(len(list(self.livro.parent.iterdir())), 2)  # sem sobras
        self.assertEqual(t.nome_de_saida(self.livro).name, "sea (português) 2.epub")

    def test_continua_de_onde_parou(self):
        self.addCleanup(setattr, t, "MAX_TRECHOS", t.MAX_TRECHOS)
        t.MAX_TRECHOS = 1
        pedidos = []

        def tradutor(lote):
            if len(pedidos) == 2:
                raise t.ErroTraducao("caiu")
            pedidos.extend(lote)
            return lote

        with self.assertRaises(t.ErroTraducao):
            t.traduzir_epub(self.livro, tradutor=tradutor)
        self.assertFalse(list(self.livro.parent.glob("*português*")))
        novos = []
        t.traduzir_epub(self.livro, tradutor=lambda lote: novos.extend(lote) or lote)
        self.assertEqual(len(novos), 2)
        self.assertFalse(set(novos) & set(pedidos))

    def test_trecho_recusado_fica_em_ingles(self):
        def tradutor(lote):
            if "Second line." in lote:
                raise t.TrechoRecusado
            return [x.upper() for x in lote]

        saida, recusados = t.traduzir_epub(self.livro, tradutor=tradutor)
        self.assertEqual(recusados, 1)
        with zipfile.ZipFile(saida) as z:
            self.assertIn("<p>Second line.</p>", z.read("OPS/cap 1.xhtml").decode())

    def test_erros_claros(self):
        with self.assertRaisesRegex(t.ErroTraducao, "original"):
            t.traduzir_epub(self.livro, self.livro)
        with self.assertRaisesRegex(t.ErroTraducao, "não encontrado"):
            t.traduzir_epub(self.livro.with_name("nada.epub"))
        cifra = ('<encryption xmlns:e="http://www.w3.org/2001/04/xmlenc#"><e:EncryptedData>'
                 '<e:EncryptionMethod Algorithm="{}"/></e:EncryptedData></encryption>')
        self.criar(**{"META-INF__encryption.xml": cifra.format("http://x/aes128-cbc")})
        with self.assertRaisesRegex(t.ErroTraducao, "DRM"):
            t.traduzir_epub(self.livro)
        self.criar(**{"META-INF__encryption.xml": cifra.format("http://www.idpf.org/2008/embedding")})
        t.traduzir_epub(self.livro, tradutor=lambda lote: lote)
        self.livro.write_text("isto não é um zip")
        with self.assertRaisesRegex(t.ErroTraducao, "válido"):
            t.traduzir_epub(self.livro)


if __name__ == "__main__":
    unittest.main()
