# Brisa OS — Linux leve, “só navegador”, para o Samsung Flash F30

Uma variante de **Debian** para o notebook **Samsung Flash F30** (Intel Celeron/Pentium
Silver, **4 GB de RAM**, **64 GB eMMC**, tela de 13,3", leitor de digital). Ele liga direto
numa tela inicial bonita, com o **Firefox** como único aplicativo, uma barra inferior
simples e desbloqueio por **digital** ou senha.

Por que fica mais leve que o Windows: um Debian com sway costuma usar em torno de
400–500 MB de RAM parado (o Windows passa de 2 GB) e poucos GB de armazenamento,
sobrando quase tudo para o Firefox. (Estimativas; confira no seu aparelho com `brisa-diagnostico`.)

![Área de trabalho](docs/area-de-trabalho.jpg)

| Inicialização | Tela de bloqueio (digital ou senha) |
|---|---|
| ![Boot](docs/inicializacao.jpg) | ![Bloqueio](docs/bloqueio.jpg) |

| Tema escuro (padrão) | Tema claro |
|---|---|
| ![Início escuro](docs/inicio-escuro.jpg) | ![Início claro](docs/inicio-claro.jpg) |

*As imagens são prévias geradas a partir dos arquivos do sistema; no notebook os
atalhos mostram os ícones reais dos sites.*

### Visual

- **Boot limpo:** sem menu nem texto rolando, só o logo do Brisa com três pontos pulsando.
- **Tela de bloqueio** com o papel de parede e um anel azul; destrava com digital ou senha.
- **Firefox nas cores do sistema** (azul-noite no escuro, gelo no claro) e fonte Inter em tudo.
- **Indicador de volume e brilho** com barra, ao usar as teclas Fn.
- **Notificações discretas** no canto superior direito.
- **Tema claro/escuro** com um clique: botão ⏻ → *Trocar tema*.

---

## Instalação

> ⚠️ **Isso apaga o Windows e todos os arquivos do notebook.** Faça backup antes
> (Google Drive, pendrive etc.).

Você vai precisar de um **pendrive de 4 GB ou mais** e de internet Wi-Fi.

### 1. Criar o pendrive de instalação (no Windows)

1. Baixe o Debian “netinst” para **amd64**: <https://www.debian.org/distrib/netinst>
2. Baixe o **Rufus**: <https://rufus.ie>
3. Abra o Rufus, escolha o pendrive e o arquivo `.iso` do Debian e clique em **Iniciar**.

### 2. Dar boot pelo pendrive

1. Com o notebook desligado, coloque o pendrive.
2. Ligue e fique apertando **F2** para entrar na BIOS da Samsung.
   - Em *Advanced*, desligue **Fast BIOS Mode** (se existir).
   - O **Secure Boot** pode ficar ligado (o Debian é compatível). Se o pendrive não
     aparecer, desligue-o em *Boot → Secure Boot Control*.
3. Salve (F10) e, ao religar, aperte **F10** para abrir o menu de boot e escolha o pendrive.
   (Se o F10 não abrir o menu, coloque o pendrive em primeiro lugar em *Boot → Boot Device Priority*.)

### 3. Instalar o Debian mínimo

No instalador, escolha **Install** (modo texto) e:

- Idioma **Português do Brasil**, teclado **Português Brasileiro (ABNT2)**.
- Conecte no seu Wi-Fi quando pedir.
- **Senha do root: deixe em branco** (assim o seu usuário ganha acesso ao `sudo`).
- Particionamento: **Assistido — usar o disco inteiro** → *todos os arquivos em uma partição*.
- Na tela **Seleção de software**, **desmarque** “Ambiente de trabalho Debian” e “GNOME”.
  Deixe marcado só **“utilitários de sistema padrão”**.

Ao final, retire o pendrive e reinicie.

### 4. Instalar o Brisa OS

Entre com o usuário e a senha que você criou e rode (copie e cole tudo de uma vez):

```sh
sudo apt update && sudo apt install -y git
git clone -b claude/eager-fermi-jtpj9m https://github.com/matoseb-stack/rotina.git
cd rotina/brisa-os
sudo sh install.sh
sudo reboot
```

O instalador vai pedir a **senha de desbloqueio** do usuário `brisa`. Depois de
reiniciar, o notebook entra direto na tela de bloqueio do Brisa.

> Se o Wi-Fi não conectar sozinho depois de reiniciar, clique no ícone 📶 da barra
> e escolha a sua rede.

### 5. Cadastrar a digital

Aperte **Super+T** (Super é a tecla do Windows) para abrir o terminal e rode:

```sh
brisa-enroll-finger
```

Encoste o dedo no leitor várias vezes até concluir. A partir daí a tela de bloqueio
destrava com a digital (ou a senha, como alternativa).

---

## Leitor de digital

O Brisa usa o **fprintd**, o sistema padrão de digital do Linux. Ele funciona com a
maioria dos leitores Synaptics, Elan, Goodix e Validity, mas **não com todos**. Como eu
não sei qual chip o seu Flash F30 usa, confira depois de instalar:

```sh
brisa-diagnostico
```

- **“leitor reconhecido pelo fprintd”** → é só cadastrar a digital (passo 5).
- **“leitor não suportado”** → o comando mostra o ID do leitor (algo como `04f3:0c4b`).
  Procure esse ID em <https://fprint.freedesktop.org/supported-devices.html>. Se não
  estiver na lista, o desbloqueio fica só com senha. Anote esse ID para procurar
  um driver alternativo.

---

## Como se usa

| Ação | Como |
|---|---|
| Tela inicial | botão ⌂ da barra ou **Super+H** |
| Voltar / avançar | botão ← da barra, ou **2 dedos para os lados** no touchpad |
| Nova aba | botão ＋, **Ctrl+T**, ou 3 dedos para cima |
| Atalhos da tela inicial | clique em **Editar atalhos** (adicione/remova sites) |
| Wi-Fi | ícone 📶 da barra |
| Volume e brilho | teclas **Fn** do notebook ou ícones da barra |
| Bloquear | **Super+L** ou fechar a tampa |
| Desligar / reiniciar / terminal / tema | botão ⏻, **Super+Esc** ou 3 dedos para baixo |
| Captura de tela | **Print Screen** (salva na pasta pessoal) |

**Ajustes** (tempo para apagar a tela, digital, bloquear ao ligar):

```sh
sudo nano /etc/brisa/brisa.conf
```

**Tamanho de tudo na tela:** altere `output * scale 1.25` em
`~/.config/sway/config` (1 = menor, 1.5 = maior) e reinicie.

---

## O que vem no sistema

| Parte | Escolha | Por quê |
|---|---|---|
| Base | **Debian** mínimo | Estável, leve, drivers Intel prontos |
| Interface | **sway** (Wayland) + **waybar** | Muito leve; uma janela em tela cheia por vez |
| Navegador | **Firefox ESR** (Wayland nativo) | Gestos do touchpad, vídeo acelerado, sem telemetria |
| Tela inicial | Página local própria | Relógio, busca e atalhos editáveis; tema claro/escuro |
| Login | **greetd** (entra direto) + **swaylock** | Liga já na tela de bloqueio |
| Digital | **fprintd** + PAM | Destrava a tela e também o `sudo` |
| Memória | **zram** (zstd) + ajustes do kernel | Swap comprimida na RAM: mais abas sem travar |
| Bateria | **TLP** | Economia de energia automática |
| Vídeo | **intel-media-va-driver** | Vídeos do YouTube decodificados pela GPU (menos CPU e calor) |
| Anúncios | uBlock Origin | Páginas mais leves = menos RAM e bateria |

## Estrutura

```
brisa-os/
├── install.sh                         # instalador (Debian 12+)
├── docs/                              # capturas de tela
└── rootfs/                            # copiado para / pelo instalador
    ├── etc/brisa/brisa.conf           # ajustes do usuário
    ├── etc/greetd/config.toml         # login automático
    ├── etc/firefox/policies/          # políticas do Firefox (sem telemetria, uBlock, início)
    ├── etc/sysctl.d/90-brisa.conf     # memória
    ├── etc/skel/.config/              # sway, waybar, wofi, foot
    ├── usr/local/bin/brisa-*          # navegador, bloqueio, digital, energia, diagnóstico
    └── usr/share/brisa/               # tela inicial, perfil do Firefox, papel de parede
```

## Limitações conhecidas

- O menu do GRUB fica escondido. Para entrar no modo de recuperação, aperte **Esc**
  várias vezes logo ao ligar.

- Netflix, Disney+ e afins funcionam: na primeira vez, o Firefox baixa o componente de
  DRM (Widevine) sozinho. Aceite o aviso “Ativar DRM”.
- O armazenamento eMMC de 64 GB é lento comparado a um SSD. O Brisa reduz as gravações
  em disco, mas a primeira abertura do Firefox depois de ligar leva alguns segundos.
- O áudio dos notebooks Intel dessa geração depende do firmware SOF. Se não sair som,
  rode `brisa-diagnostico`.
