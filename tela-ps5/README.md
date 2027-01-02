# Tela do PS5 no Linux

Mostra a imagem e o som do PS5 numa janela do computador, pela rede de casa. Não precisa de placa de captura.
É só isso: sem menus, sem conta salva e sem controle. O programa tem cerca de 1,2 MB e é escrito em C.

O PS5 só transmite a tela pelo Uso Remoto (Remote Play), que é fechado. A parte do protocolo vem da biblioteca do
[chiaki-ng](https://github.com/streetpea/chiaki-ng) 1.10.1, sem a interface gráfica dele.

## Instalar

```bash
git clone https://github.com/matoseb-stack/rotina.git && cd rotina/tela-ps5 && ./instalar.sh
```

Funciona em Ubuntu, Debian e Mint (`apt`), Fedora (`dnf`) e Arch (`pacman`). Só o Ubuntu 24.04 foi testado.

## Parear (uma vez só)

1. No PS5, em **Configurações → Sistema → Uso Remoto**, ative o Uso Remoto.
2. Veja o IP do PS5 em **Configurações → Rede → Status da conexão**.
3. No computador, descubra o código da sua conta e siga o que aparecer na tela:

   ```bash
   tela-ps5-conta
   ```

4. No PS5, na tela do Uso Remoto, escolha a opção de vincular um dispositivo. Aparece um PIN de 8 números.
5. Com o PIN ainda na tela, troque os três valores e rode:

   ```bash
   tela-ps5 parear IP_DO_PS5 CODIGO_DA_CONTA PIN
   ```

## Usar

Abra **Tela do PS5** no menu de programas ou rode:

```bash
tela-ps5
```

| Opção | Efeito |
|---|---|
| `--720` | 720p em vez de 1080p (mais leve) |
| `--30` | 30 quadros por segundo em vez de 60 (mais leve) |
| `--mudo` | sem som |
| `--foto-pedida ARQUIVO` | quando o arquivo existe e está vazio, põe nele uma foto da tela, para o TeleMatos ler a posição |
| `--ip IP` | usa outro endereço, se o do PS5 mudou |
| `--detalhes` | mostra o registro da conexão, para achar problemas |

Teclas: `F`, `F11` ou clique duplo para tela cheia; `Esc` ou `Q` para sair.

Cabo de rede no PS5 e no computador reduz atraso e travadas.

Para gravar e comparar suas voltas no Gran Turismo 7, veja o [TeleMatos](../telematos).

## Limites

- Ainda não foi testado com um PS5 real.
- Alguns jogos e aplicativos bloqueiam o Uso Remoto (serviços de filmes, por exemplo).
- O PS5 aceita um aparelho por vez no Uso Remoto.
- O programa não liga o PS5: ele precisa estar ligado.
- As chaves do pareamento ficam em `~/.local/share/tela-ps5/chaves`, legíveis só pelo seu usuário. Não compartilhe.

## Testar sem o PS5

Depois de instalar (precisa também de `ffmpeg` e `xvfb`):

```bash
cmake --build build/obra --target tela-ps5-teste
ffmpeg -y -f lavfi -i color=red:s=1920x1080:r=60:d=3 -vf scale=out_color_matrix=bt709,format=yuv420p -c:v libx264 -tune zerolatency build/v.h264
XDG_DATA_HOME="$(mktemp -d)" SDL_AUDIODRIVER=dummy xvfb-run -a build/obra/tela-ps5-teste build/v.h264
```

## Licença

Por usar o chiaki-ng, os arquivos desta pasta seguem a mesma licença dele: AGPL-3.0, com exceção para o OpenSSL.
