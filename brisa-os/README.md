# Brisa OS — Linux leve com cara de Windows, para o notebook Samsung Flash F30

Uma variante de **Debian** para o notebook **Samsung Flash F30** (Intel Celeron/Pentium
Silver, **4 GB de RAM**, **64 GB eMMC**, tela de 13,3", leitor de digital). Visual
parecido com o Windows: barra de tarefas embaixo, menu Iniciar com busca, relógio com
data, janelas com minimizar/maximizar/fechar à direita e o **Firefox** como navegador.

![Área de trabalho](docs/area-de-trabalho.jpg)

*Prévia (simulação). No notebook os ícones são os do tema Papirus.*

| Inicialização |
|---|
| ![Boot](docs/inicializacao.jpg) |

## Por que é mais leve que o Windows

- Interface **Xfce**: usa em torno de 500–700 MB de RAM parada (o Windows passa de 2 GB).
- **zram**: parte da RAM vira swap comprimida, então dá para abrir mais abas sem travar.
- **TLP**: economia de bateria automática.
- **Aceleração de vídeo Intel**: o YouTube usa a placa de vídeo, não o processador.
- Sem telemetria, sem atualizações forçadas, sem programas de fundo desnecessários.

*(Valores de memória são estimativas; confira no seu notebook com `brisa-diagnostico`.)*

## Como se usa (igual ao Windows)

| Ação | Como |
|---|---|
| Menu Iniciar | **tecla Windows** ou o logo no canto esquerdo da barra |
| Procurar um programa | abra o menu e comece a digitar |
| Firefox / Arquivos | ícones fixados na barra |
| Explorador de arquivos | **Windows + E** |
| Trocar de janela | **Alt + Tab** |
| Fechar janela | **Alt + F4** ou ✕ |
| Janela na metade da tela | **Windows + ←/→** (ou arrastar até a borda) |
| Maximizar / minimizar | **Windows + ↑ / ↓** |
| Mostrar a área de trabalho | **Windows + D** ou o canto direito da barra |
| Bloquear a tela | **Windows + L** |
| Gerenciador de tarefas | **Ctrl + Shift + Esc** |
| Captura de tela | **Print Screen**, ou **Windows + Shift + S** para recortar |
| Configurações | **Windows + I** |
| Terminal | **Ctrl + Alt + T** |
| Wi-Fi, som, bateria | ícones perto do relógio |

**Tema escuro:** Menu → Configurações → Aparência → escolha **Materia-dark-compact**
(e em Gerenciador de janelas, o mesmo nome).

---

## Instalação

> ⚠️ **Isso apaga o Windows e todos os arquivos do notebook.** Faça backup antes.

Você vai precisar de um **pendrive de 4 GB ou mais**, internet Wi-Fi e o carregador ligado.

### 1. Criar o pendrive (no Windows)

1. Baixe o Debian “netinst” para **amd64**: <https://www.debian.org/distrib/netinst>
2. Baixe o **Rufus** (versão **Portátil**, não precisa instalar): <https://rufus.ie/pt_BR/>
3. Abra o Rufus e preencha:
   - **Dispositivo:** o pendrive
   - **Seleção de boot:** SELECIONAR → o arquivo `.iso` do Debian
   - **Esquema de partição:** GPT · **Sistema de destino:** UEFI (não CSM)
4. **INICIAR** → na pergunta sobre ISOHybrid escolha **“Gravar no modo Imagem DD”** → OK → OK.
5. Espere aparecer **PRONTO** e clique em **FECHAR**.

### 2. Dar boot pelo pendrive

1. Desligue o notebook com o pendrive conectado.
2. Ligue apertando **F10** várias vezes e escolha o pendrive (**“UEFI: …”**).
3. Se o Windows abrir mesmo assim: ligue apertando **F2** (BIOS) → *Advanced* →
   **Fast BIOS Mode: Off** → *Boot* → **Secure Boot Control: Off** → **F10** para salvar.

### 3. Instalar o Debian mínimo

No menu do pendrive escolha **Graphical install** e:

| Tela | O que fazer |
|---|---|
| Idioma / país / teclado | **Português do Brasil** → **Brasil** → **Português Brasileiro** |
| Rede | sua rede Wi-Fi e a senha |
| Nome da máquina | `brisa` (domínio vazio) |
| **Senha do root** | **deixe em branco nas duas vezes** |
| Seu nome, usuário e senha | este será o seu login no notebook. **Anote a senha** |
| Particionamento | **Assistido – usar o disco inteiro** |
| Disco | o de **~62 GB** (`mmcblk0`), **não o pendrive** |
| Esquema | **Todos os arquivos em uma partição** → Finalizar → **Sim** |
| Espelho | **Brasil** → `deb.debian.org`, proxy vazio |
| **Seleção de software** | **desmarque** “Ambiente de área de trabalho Debian” e “GNOME”; deixe só **“utilitários de sistema padrão”** |
| Fim | **tire o pendrive** e clique em Continuar |

### 4. Instalar o Brisa

Na tela preta, entre com seu usuário e senha (a senha não aparece enquanto digita) e cole:

```sh
sudo apt update && sudo apt install -y git
git clone -b claude/eager-fermi-jtpj9m https://github.com/matoseb-stack/rotina.git
cd rotina/brisa-os
sudo sh install.sh
sudo reboot
```

Depois de reiniciar aparece a tela de login com o seu nome. Na primeira entrada o
sistema termina de se configurar (atalhos e papel de parede) e mostra um aviso de
boas-vindas.

> Se o Wi-Fi não conectar sozinho, clique no ícone de rede perto do relógio e escolha a sua rede.

### 5. Cadastrar a digital

Abra o terminal com **Ctrl + Alt + T** e rode:

```sh
brisa-enroll-finger
```

A digital passa a valer na tela de login, no bloqueio de tela e no `sudo`.

---

## Leitor de digital

O Brisa usa o **fprintd**, o sistema padrão de digital do Linux. Ele funciona com a
maioria dos leitores Synaptics, Elan, Goodix e Validity, mas **não com todos**. Confira
depois de instalar:

```sh
brisa-diagnostico
```

- **“leitor reconhecido pelo fprintd”** → é só cadastrar a digital (passo 5).
- **“leitor não suportado”** → o comando mostra o ID do leitor (algo como `04f3:0c4b`).
  Procure esse ID em <https://fprint.freedesktop.org/supported-devices.html>. Se não
  estiver na lista, o login fica só com senha.

---

## O que vem no sistema

| Parte | Escolha |
|---|---|
| Base | **Debian** mínimo |
| Área de trabalho | **Xfce** com barra estilo Windows e menu **Whisker** (Iniciar com busca) |
| Visual | tema **Materia**, ícones **Papirus**, fonte **Inter**, papel de parede e boot do Brisa |
| Navegador | **Firefox ESR** em português, com uBlock Origin e sem telemetria |
| Arquivos | **Thunar** (com pendrives e lixeira) |
| Login | **LightDM** com digital ou senha |
| Memória / bateria | **zram** + ajustes do kernel · **TLP** |
| Drivers | firmware Intel de Wi-Fi e áudio, aceleração de vídeo VA-API |

## Estrutura

```
brisa-os/
├── install.sh                         # instalador (Debian 12+)
├── docs/                              # prévias
└── rootfs/                            # copiado para / pelo instalador
    ├── etc/skel/.config/xfce4/        # barra, menu Iniciar, tema, janelas, energia
    ├── etc/lightdm/                   # tela de login
    ├── etc/X11/xorg.conf.d/           # touchpad (toque = clique)
    ├── etc/firefox/policies/          # políticas do Firefox
    ├── etc/sysctl.d/90-brisa.conf     # memória
    ├── usr/local/bin/brisa-*          # diagnóstico, digital, primeira configuração
    └── usr/share/                     # logo, papel de parede, tema de boot, prefs do Firefox
```

## Limitações conhecidas

- O menu do GRUB fica escondido. Para o modo de recuperação, aperte **Esc** várias vezes ao ligar.
- Netflix e afins: na primeira vez, aceite o aviso do Firefox para **ativar DRM**.
- O armazenamento eMMC é mais lento que um SSD: a primeira abertura do Firefox depois de
  ligar leva alguns segundos.
- Se não sair som, rode `brisa-diagnostico`.
