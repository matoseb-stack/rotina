# Tradutor de EPUB

Traduz livros EPUB do inglês para o português do Brasil, mantendo capa, imagens, itálicos, notas, links e índice.
É um arquivo Python só, sem bibliotecas para instalar e sem chave de API.

No celular (iPhone ou Android), use https://matoseb-stack.github.io/rotina/tradutor, sem instalar nada. A página tem a
mesma lógica, em `src/lib/epub.ts`: ao mudar uma, mude a outra.

## Windows

1. Instale o Python (uma vez só). No PowerShell:

   ```powershell
   winget install --exact --id Python.Python.3.13
   ```

2. Feche e abra o PowerShell de novo e baixe o programa:

   ```powershell
   curl.exe -L -o "$HOME\tradutor_epub.py" https://raw.githubusercontent.com/matoseb-stack/rotina/main/tradutor-epub/tradutor_epub.py
   ```

3. Abra a janela do tradutor:

   ```powershell
   py "$HOME\tradutor_epub.py"
   ```

## Linux (Debian/Ubuntu)

```bash
sudo apt update && sudo apt install -y python3 python3-tk curl
curl -L -o "$HOME/tradutor_epub.py" https://raw.githubusercontent.com/matoseb-stack/rotina/main/tradutor-epub/tradutor_epub.py
python3 "$HOME/tradutor_epub.py"
```

## Como usar

Clique em **Escolher livro e traduzir**. O resultado é salvo ao lado do original, como `Livro (português).epub`;
o original não é alterado. Um romance leva alguns minutos.

Se a internet cair ou você fechar a janela, traduza o mesmo livro de novo: ele continua de onde parou. O progresso
fica num arquivo `.traducao-parcial` ao lado do livro, apagado no final.

Pelo terminal, sem janela:

```bash
python3 "$HOME/tradutor_epub.py" "livro.epub" -o "livro traduzido.epub"
```

## Limites

- Usa o serviço web gratuito do Google Tradutor, que não é uma API oficial: o texto do livro é enviado ao Google, e
  o serviço pode limitar o uso ou mudar sem aviso.
- É tradução automática: serve para ler e entender, mas erra trocadilhos, expressões antigas e, às vezes, nomes.
- Não abre livros com proteção contra cópia (DRM), como a maioria dos comprados em lojas.
- Não traduz texto dentro de imagens nem trechos de código.

## Testes

```bash
cd tradutor-epub && python3 -m unittest
```
