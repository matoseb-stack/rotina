#!/bin/sh
# Brisa OS — transforma um Debian mínimo (sem ambiente gráfico) em um sistema
# "só navegador" leve e bonito para o notebook Samsung Flash F30
# (Intel Celeron/Pentium Silver, 4 GB de RAM, 64 GB eMMC, leitor de digital).
#
# Uso (como root, dentro da pasta brisa-os):
#   sh install.sh                    # pergunta a senha do usuário "brisa"
#   BRISA_PASSWORD=1234 sh install.sh
set -eu

HERE="$(cd "$(dirname "$0")" && pwd)"
USER_NAME="brisa"

say()  { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m   aviso:\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31mErro:\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "rode como root (ex.: sudo sh install.sh)"
[ -d "$HERE/rootfs" ] || die "pasta rootfs/ não encontrada ao lado do install.sh"
command -v apt-get >/dev/null 2>&1 || die "este instalador é para Debian 12 ou mais novo"

# ---------------------------------------------------------------- repositórios
# Wi-Fi e áudio Intel precisam do componente "non-free-firmware".
say "Conferindo repositórios (non-free-firmware)..."
if [ -f /etc/apt/sources.list ]; then
    sed -i -E '/^deb(-src)? /{/non-free-firmware/! s/$/ non-free-firmware/}' /etc/apt/sources.list
fi
for f in /etc/apt/sources.list.d/*.sources; do
    [ -f "$f" ] || continue
    sed -i -E '/^Components:/{/non-free-firmware/! s/$/ non-free-firmware/}' "$f"
done

# ---------------------------------------------------------------- pacotes
PKGS="sway swaybg swayidle swaylock waybar wofi foot wtype grim jq procps usbutils
  greetd dbus-user-session polkitd
  firefox-esr xdg-desktop-portal-wlr
  network-manager network-manager-gnome
  pipewire pipewire-pulse wireplumber brightnessctl
  fprintd libpam-fprintd
  fonts-inter fonts-noto-core fonts-noto-color-emoji locales zram-tools
  intel-microcode intel-media-va-driver firmware-iwlwifi firmware-sof-signed
  firmware-misc-nonfree firmware-realtek tlp
  plymouth plymouth-label mako-notifier libnotify-bin adwaita-icon-theme"

say "Instalando pacotes (sem 'recommends', para economizar espaço)..."
export DEBIAN_FRONTEND=noninteractive
apt-get update
for p in $PKGS; do
    apt-get install -y --no-install-recommends "$p" >/dev/null 2>&1 || warn "pacote '$p' indisponível, pulando"
done

command -v sway >/dev/null        || die "sway não foi instalado; verifique a internet e os repositórios"
command -v firefox-esr >/dev/null || command -v firefox >/dev/null || die "Firefox não foi instalado"

# ---------------------------------------------------------------- arquivos
say "Copiando arquivos do Brisa OS..."
cp -a "$HERE/rootfs/." /
chmod 755 /usr/local/bin/brisa-*
for d in /usr/lib/firefox-esr/distribution /usr/lib/firefox/distribution; do
    if [ -d "$(dirname "$d")" ]; then
        mkdir -p "$d" && cp /etc/firefox/policies/policies.json "$d/"
    fi
done

# ---------------------------------------------------------------- boot bonito
# Sem menu do GRUB e sem texto rolando: só o logo do Brisa até a tela de bloqueio.
say "Configurando a tela de inicialização..."
if [ -f /etc/default/grub ]; then
    sed -i -E 's/^#?GRUB_TIMEOUT=.*/GRUB_TIMEOUT=0/' /etc/default/grub
    grep -q '^GRUB_TIMEOUT_STYLE=' /etc/default/grub \
        && sed -i 's/^GRUB_TIMEOUT_STYLE=.*/GRUB_TIMEOUT_STYLE=hidden/' /etc/default/grub \
        || echo 'GRUB_TIMEOUT_STYLE=hidden' >> /etc/default/grub
    sed -i -E 's/^GRUB_CMDLINE_LINUX_DEFAULT=.*/GRUB_CMDLINE_LINUX_DEFAULT="quiet splash loglevel=3 rd.udev.log_level=3 vt.global_cursor_default=0"/' /etc/default/grub
    update-grub >/dev/null 2>&1 || warn "não consegui atualizar o GRUB"
fi
# Driver de vídeo Intel carregado cedo, para o logo aparecer já no início.
if [ -f /etc/initramfs-tools/modules ] && ! grep -q '^i915' /etc/initramfs-tools/modules; then
    echo i915 >> /etc/initramfs-tools/modules
fi
if command -v plymouth-set-default-theme >/dev/null; then
    plymouth-set-default-theme -R brisa >/dev/null 2>&1 || warn "não consegui ativar o tema de boot"
fi

# ---------------------------------------------------------------- usuário
if ! id "$USER_NAME" >/dev/null 2>&1; then
    say "Criando usuário '$USER_NAME'..."
    useradd -m -s /bin/bash "$USER_NAME"
fi
for g in video input audio netdev plugdev sudo; do
    if getent group "$g" >/dev/null 2>&1; then usermod -aG "$g" "$USER_NAME"; fi
done
mkdir -p "/home/$USER_NAME/.config"
cp -a /etc/skel/.config/. "/home/$USER_NAME/.config/"
chown -R "$USER_NAME:$USER_NAME" "/home/$USER_NAME"

if [ -z "${BRISA_PASSWORD:-}" ]; then
    say "Defina a senha de desbloqueio do usuário '$USER_NAME':"
    passwd "$USER_NAME"
else
    echo "$USER_NAME:$BRISA_PASSWORD" | chpasswd
fi

# ---------------------------------------------------------------- idioma e teclado
sed -i 's/^# *pt_BR.UTF-8/pt_BR.UTF-8/' /etc/locale.gen
locale-gen >/dev/null
update-locale LANG=pt_BR.UTF-8

# ---------------------------------------------------------------- digital
# Permite usar a digital também no sudo e no login de texto (o bloqueio de tela
# usa o brisa-fingerprint-unlock).
if command -v pam-auth-update >/dev/null && [ -f /usr/share/pam-configs/fprintd ]; then
    pam-auth-update --enable fprintd >/dev/null 2>&1 || true
fi

# ---------------------------------------------------------------- memória e energia
say "Configurando zram (swap comprimida em RAM, ideal para 4 GB)..."
printf 'ALGO=zstd\nPERCENT=50\nPRIORITY=100\n' > /etc/default/zramswap
sysctl -p /etc/sysctl.d/90-brisa.conf >/dev/null 2>&1 || true

# Deixa o NetworkManager cuidar do Wi-Fi (o instalador do Debian costuma
# configurá-lo em /etc/network/interfaces, o que impede o ícone 📶 de funcionar).
if [ -f /etc/network/interfaces ] && grep -qE '^(auto|allow-hotplug|iface) +(wl|en|eth)' /etc/network/interfaces; then
    cp /etc/network/interfaces /etc/network/interfaces.antes-do-brisa
    printf 'auto lo\niface lo inet loopback\n' > /etc/network/interfaces
    warn "Wi-Fi passou para o NetworkManager: após reiniciar, conecte pelo ícone 📶."
fi

# ---------------------------------------------------------------- serviços
say "Ativando serviços..."
systemctl enable NetworkManager greetd zramswap tlp >/dev/null 2>&1 || true
systemctl set-default graphical.target >/dev/null
for s in cups cups-browsed ModemManager apt-daily.timer apt-daily-upgrade.timer man-db.timer; do
    systemctl disable "$s" >/dev/null 2>&1 || true
done

say "Pronto! Reinicie (sudo reboot): o notebook vai mostrar o logo do Brisa e cair na tela de bloqueio."
say "Para cadastrar a digital: Super+T (terminal) e rode 'brisa-enroll-finger'."
say "Para checar o hardware: 'brisa-diagnostico'."
