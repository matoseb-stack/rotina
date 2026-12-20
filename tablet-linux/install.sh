#!/bin/sh
# Brisa OS — transforma uma instalação mínima de Linux em um sistema
# "só navegador" leve, bonito e pensado para toque.
#
# Bases suportadas:
#   - postmarketOS / Alpine Linux (apk + OpenRC)   -> recomendado para tablets
#   - Debian 12+/Mobian/Ubuntu (apt + systemd)     -> PCs, VMs e tablets x86/ARM
#
# Uso (como root, dentro da pasta tablet-linux):
#   sh install.sh                 # pergunta a senha/PIN do usuário "brisa"
#   BRISA_PASSWORD=1234 sh install.sh
set -eu

HERE="$(cd "$(dirname "$0")" && pwd)"
USER_NAME="brisa"

say()  { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31mErro:\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "rode como root (ex.: sudo sh install.sh)"
[ -d "$HERE/rootfs" ] || die "pasta rootfs/ não encontrada ao lado do install.sh"

if command -v apk >/dev/null 2>&1; then
    BASE=alpine
elif command -v apt-get >/dev/null 2>&1; then
    BASE=debian
else
    die "base não suportada (precisa de apk ou apt-get)"
fi
say "Base detectada: $BASE"

# ---------------------------------------------------------------- pacotes
ALPINE_PKGS="sway swaybg swayidle swaylock waybar wofi foot wtype wvkbd jq procps
  greetd greetd-agreety seatd elogind polkit-elogind dbus
  firefox xdg-desktop-portal xdg-desktop-portal-wlr mesa-dri-gallium
  networkmanager networkmanager-wifi network-manager-applet
  pipewire pipewire-pulse wireplumber brightnessctl iio-sensor-proxy
  fprintd font-inter font-noto font-noto-emoji musl-locales zram-init"

DEBIAN_PKGS="sway swaybg swayidle swaylock waybar wofi foot wtype wvkbd jq procps
  greetd dbus-user-session polkitd
  firefox-esr xdg-desktop-portal-wlr
  network-manager network-manager-gnome
  pipewire pipewire-pulse wireplumber brightnessctl iio-sensor-proxy
  fprintd libpam-fprintd fonts-inter fonts-noto-core fonts-noto-color-emoji
  locales zram-tools"

if [ "$BASE" = alpine ]; then
    say "Instalando pacotes (apk)..."
    # Pacotes ausentes em alguma versão não derrubam a instalação inteira.
    apk update
    for p in $ALPINE_PKGS; do apk add --no-interactive "$p" >/dev/null 2>&1 || echo "   (aviso: pacote '$p' indisponível, pulando)"; done
    GREETER_USER=greetd
else
    say "Instalando pacotes (apt, sem 'recommends' para economizar espaço)..."
    export DEBIAN_FRONTEND=noninteractive
    apt-get update
    for p in $DEBIAN_PKGS; do apt-get install -y --no-install-recommends "$p" >/dev/null 2>&1 || echo "   (aviso: pacote '$p' indisponível, pulando)"; done
    GREETER_USER=_greetd
fi

command -v sway >/dev/null    || die "sway não foi instalado; verifique a conexão e os repositórios"
command -v firefox >/dev/null || command -v firefox-esr >/dev/null || die "Firefox não foi instalado"

# ---------------------------------------------------------------- arquivos
say "Copiando arquivos do Brisa OS..."
cp -a "$HERE/rootfs/." /
chmod 755 /usr/local/bin/brisa-*
sed -i "s/^user = \"greeter\"/user = \"$GREETER_USER\"/" /etc/greetd/config.toml
# Firefox ESR do Debian também lê /etc/firefox/policies; alguns empacotamentos leem só este:
for d in /usr/lib/firefox/distribution /usr/lib/firefox-esr/distribution; do
    [ -d "$(dirname "$d")" ] && mkdir -p "$d" && cp /etc/firefox/policies/policies.json "$d/" || true
done

# ---------------------------------------------------------------- usuário
if ! id "$USER_NAME" >/dev/null 2>&1; then
    say "Criando usuário '$USER_NAME'..."
    if [ "$BASE" = alpine ]; then
        adduser -D -s /bin/sh "$USER_NAME"
    else
        useradd -m -s /bin/bash "$USER_NAME"
    fi
fi
for g in video input audio netdev plugdev seat wheel; do
    getent group "$g" >/dev/null 2>&1 && { addgroup "$USER_NAME" "$g" 2>/dev/null || usermod -aG "$g" "$USER_NAME" 2>/dev/null || true; } || true
done
# Garante as configs do sway/waybar no usuário (mesmo se ele já existia).
mkdir -p "/home/$USER_NAME/.config"
cp -a /etc/skel/.config/. "/home/$USER_NAME/.config/"
chown -R "$USER_NAME:$USER_NAME" "/home/$USER_NAME"

if [ -z "${BRISA_PASSWORD:-}" ]; then
    say "Defina a senha/PIN de desbloqueio do usuário '$USER_NAME':"
    passwd "$USER_NAME"
else
    echo "$USER_NAME:$BRISA_PASSWORD" | chpasswd
fi

# ---------------------------------------------------------------- idioma
if [ "$BASE" = debian ]; then
    sed -i 's/^# *pt_BR.UTF-8/pt_BR.UTF-8/' /etc/locale.gen && locale-gen >/dev/null
    update-locale LANG=pt_BR.UTF-8
else
    echo 'export LANG=pt_BR.UTF-8' > /etc/profile.d/brisa-locale.sh
fi

# ---------------------------------------------------------------- memória (zram)
say "Configurando zram (swap comprimida em RAM, ideal para 4 GB)..."
if [ "$BASE" = alpine ]; then
    if [ -f /etc/conf.d/zram-init ]; then
        sed -i 's/^num_devices=.*/num_devices=1/' /etc/conf.d/zram-init
        cat >> /etc/conf.d/zram-init <<'EOF'
# Brisa OS
type0=swap
flag0=
size0=2048
maxs0=1
algo0=zstd
EOF
    fi
else
    printf 'ALGO=zstd\nPERCENT=50\nPRIORITY=100\n' > /etc/default/zramswap
fi
sysctl -p /etc/sysctl.d/90-brisa.conf >/dev/null 2>&1 || true

# ---------------------------------------------------------------- serviços
say "Ativando serviços..."
if [ "$BASE" = alpine ]; then
    for s in dbus elogind seatd networkmanager zram-init; do
        [ -e "/etc/init.d/$s" ] && rc-update add "$s" default >/dev/null 2>&1 || true
    done
    [ -e /etc/init.d/greetd ] && rc-update add greetd default >/dev/null || true
    # Desliga o que não é necessário em um tablet só-navegador, se existir.
    for s in sshd chronyd; do
        [ -e "/etc/init.d/$s" ] && rc-update del "$s" default >/dev/null 2>&1 || true
    done
else
    systemctl enable NetworkManager greetd >/dev/null 2>&1 || true
    systemctl enable zramswap >/dev/null 2>&1 || true
    systemctl set-default graphical.target >/dev/null
    for s in cups cups-browsed ModemManager apt-daily.timer apt-daily-upgrade.timer man-db.timer; do
        systemctl disable --now "$s" >/dev/null 2>&1 || true
    done
fi

say "Pronto! Reinicie o aparelho: ele vai entrar direto na tela inicial do Brisa."
say "Digital (se o leitor for suportado): depois do primeiro login, rode 'brisa-enroll-finger'."
