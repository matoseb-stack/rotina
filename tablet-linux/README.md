# Brisa OS — Linux leve, “só navegador”, para tablet

Uma variante de Linux para tablets com **4 GB de RAM / 64 GB**: liga direto em uma
tela inicial bonita, com o **Firefox** como único aplicativo, barra inferior com botões
grandes, teclado na tela, rotação automática e desbloqueio por PIN ou digital
(quando o leitor é suportado).

| Tema escuro | Tema claro (automático) |
|---|---|
| ![Início escuro](docs/inicio-escuro.png) | ![Início claro](docs/inicio-claro.png) |

---

## ⚠️ Antes de tudo: o seu tablet aceita Linux?

Tablets Samsung saem de fábrica com Android e **bootloader travado**. Para instalar
Linux é preciso:

1. **Descobrir o modelo exato.** “Flash F30” não é um nome de modelo da Samsung que
   eu reconheça. Vá em *Configurações → Sobre o tablet → Número do modelo*. Vai
   aparecer algo como `SM-X200`, `SM-P610`, `SM-T505`.
2. **Ver se o modelo tem port do postmarketOS** (o Linux para celulares e tablets):
   <https://wiki.postmarketos.org/wiki/Devices> → procure pelo código `SM-…`.
   - Se estiver lá (de preferência na categoria *community* ou *testing*, com Wi-Fi,
     tela e toque funcionando), siga o **Caminho A**.
   - Se **não** estiver, instalar Linux nativo hoje **não é viável** sem
     desenvolver drivers. Veja o **Caminho C**.
3. **Aceitar os riscos:** desbloquear o bootloader **apaga tudo**, dispara o
   **Knox** (irreversível: Samsung Pass, Pasta Segura e garantia podem deixar de
   funcionar) e há risco de deixar o aparelho inutilizável se algo der errado.

### Sobre a biometria (digital)

O Brisa já vem com desbloqueio por digital via **fprintd**. Porém, os leitores de
digital dos tablets Samsung usam drivers fechados do Android e, na prática,
**quase nunca funcionam no Linux**. Se o leitor não for reconhecido, o sistema usa
automaticamente o **PIN/senha** no bloqueio de tela. Em PCs/notebooks com leitor
compatível (lista: <https://fprint.freedesktop.org/supported-devices.html>), a
digital funciona normalmente.

---

## Caminho A — tablet com suporte no postmarketOS (recomendado)

No computador (Linux), instale o `pmbootstrap` e gere uma imagem **sem interface**:

```sh
pip install --user pmbootstrap
pmbootstrap init        # escolha o fabricante "samsung", o seu modelo e, em "User interface", escolha "none"
pmbootstrap install
pmbootstrap flasher flash_rootfs
pmbootstrap flasher flash_kernel
```

(O passo exato de gravação muda de modelo para modelo: siga a página do seu
aparelho na wiki do postmarketOS.)

Ligue o tablet, conecte no Wi-Fi pelo terminal e instale o Brisa:

```sh
sudo nmcli device wifi connect "NOME_DA_REDE" password "SENHA_DA_REDE"
sudo apk add git
git clone https://github.com/matoseb-stack/rotina.git
cd rotina/tablet-linux
sudo sh install.sh
sudo reboot
```

## Caminho B — testar antes no PC ou em máquina virtual

Instale um **Debian 12/13 mínimo** (sem ambiente gráfico) num PC velho ou numa VM
(VirtualBox/GNOME Boxes) e rode:

```sh
sudo apt update && sudo apt install -y git
git clone https://github.com/matoseb-stack/rotina.git
cd rotina/tablet-linux
sudo sh install.sh
sudo reboot
```

Também serve para tablets **x86** (Intel/AMD) que aceitam boot por pendrive.

## Caminho C — tablet sem suporte

Sem port do postmarketOS, o mais próximo do resultado sem trocar o sistema é deixar
o Android “com cara de Brisa”: Firefox como navegador padrão, abrindo a tela inicial
deste projeto (`rootfs/usr/share/brisa/home/index.html`, que dá para hospedar no
GitHub Pages) e um launcher minimalista. Não é Linux de verdade, mas não traz risco
ao aparelho.

---

## O que vem no sistema

| Parte | Escolha | Por quê |
|---|---|---|
| Base | postmarketOS/Alpine (ou Debian) | Alpine em ociosidade usa ~150 MB de RAM |
| Interface | **sway** (Wayland) + **waybar** | Leve, estável, suporta toque e gestos |
| Navegador | **Firefox** (Wayland nativo) | Pedido do projeto; toque, zoom com pinça e rolagem suave |
| Tela inicial | Página local `index.html` | Relógio, busca e atalhos editáveis (toque em *Editar atalhos*) |
| Teclado | **wvkbd** | Teclado na tela leve, tema igual ao do sistema |
| Login | **greetd** (entra direto) + **swaylock** | Liga e já está na tela inicial; bloqueio com PIN |
| Digital | **fprintd** | Destrava o bloqueio em paralelo ao PIN |
| Memória | **zram** (zstd) + ajustes de kernel | Swap comprimida na RAM: mais abas abertas sem travar |
| Bloqueio de anúncios | uBlock Origin (instalado pela política) | Páginas mais leves = menos RAM e bateria |

### Como se usa

- **Barra inferior:** ⌂ início · ← voltar · ＋ nova aba · ⌨ teclado · volume · brilho ·
  Wi-Fi · bateria · ⏻ energia (bloquear, suspender, reiniciar, desligar).
- **Gestos com 3 dedos:** ↑ mostra o teclado, ↓ esconde, ←/→ troca de área.
- **Wi-Fi:** toque no ícone 📶 da barra.
- **Terminal:** botão ⏻ → *Terminal* (ou `Super+T` num teclado físico).
- **Cadastrar digital:** no terminal, rode `brisa-enroll-finger`.
- **Ajustes:** `sudo nano /etc/brisa/brisa.conf` (tempo para apagar a tela, rotação,
  digital, altura do teclado).
- **Tamanho de tudo na tela:** altere `output * scale 1.5` em
  `~/.config/sway/config` (1.25 = menor, 2 = maior).

## Estrutura

```
tablet-linux/
├── install.sh                         # instalador (Alpine/postmarketOS ou Debian)
├── docs/                              # capturas de tela
└── rootfs/                            # copiado para / pelo instalador
    ├── etc/brisa/brisa.conf           # ajustes do usuário
    ├── etc/greetd/config.toml         # login automático
    ├── etc/firefox/policies/          # políticas do Firefox (sem telemetria, uBlock, início)
    ├── etc/sysctl.d/90-brisa.conf     # memória
    ├── etc/skel/.config/              # sway, waybar, wofi, foot
    ├── usr/local/bin/brisa-*          # navegador, teclado, bloqueio, digital, rotação, energia
    └── usr/share/brisa/               # tela inicial, perfil do Firefox, papel de parede
```

## Limitações conhecidas

- Só funciona em tablets com port Linux (ver acima). Câmera, GPS e modem quase
  nunca funcionam nos ports de tablets Samsung; Wi-Fi, tela, toque e áudio
  variam por modelo.
- Netflix e outros serviços com DRM exigem o Widevine. O Firefox baixa sozinho em
  PCs x86_64 (Debian); em tablets ARM e no Alpine (musl), normalmente **não funciona**
  (nesse caso, o YouTube e a maioria dos sites funcionam; serviços com DRM, não).
- O botão “voltar” da barra envia `Alt+←` para o Firefox (precisa do `wtype`).
