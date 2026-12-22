#!/bin/sh
# Lessa OS — transforma um Debian mínimo (sem ambiente gráfico) em um sistema
# leve, com visual parecido com o Windows, para o notebook Samsung Flash F30
# (Intel Celeron/Pentium Silver, 4 GB de RAM, 64 GB eMMC, leitor de digital).
#
# Uso (como root, dentro da pasta brisa-os):
#   sudo sh install.sh
set -eu

HERE="$(cd "$(dirname "$0")" && pwd)"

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
PKGS="xserver-xorg-core xserver-xorg-input-libinput x11-xserver-utils xdg-user-dirs
  lightdm lightdm-gtk-greeter
  xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings xfconf
  xfce4-whiskermenu-plugin xfce4-pulseaudio-plugin xfce4-power-manager
  xfce4-notifyd xfce4-screensaver xfce4-screenshooter xfce4-taskmanager
  xfce4-terminal thunar thunar-volman gvfs gvfs-backends udisks2 ristretto mousepad
  materia-gtk-theme papirus-icon-theme adwaita-icon-theme
  firefox-esr firefox-esr-l10n-pt-br
  network-manager network-manager-gnome
  pipewire pipewire-pulse wireplumber pavucontrol
  fprintd libpam-fprintd libnotify-bin procps usbutils polkitd
  fonts-inter fonts-noto-core fonts-noto-mono fonts-noto-color-emoji locales zram-tools
  intel-microcode intel-media-va-driver firmware-iwlwifi firmware-sof-signed
  firmware-misc-nonfree firmware-realtek tlp
  zenity dmz-cursor-theme xcursor-themes lm-sensors pciutils usbutils iw libfuse2t64 libmpv2 libwebkit2gtk-4.1-0 vainfo xdg-utils
  plymouth plymouth-label"

say "Instalando pacotes (sem 'recommends', para economizar espaço). Isso demora alguns minutos..."
export DEBIAN_FRONTEND=noninteractive
apt-get update
for p in $PKGS; do
    apt-get install -y --no-install-recommends "$p" >/dev/null 2>&1 || warn "pacote '$p' indisponível, pulando"
done

command -v xfce4-session >/dev/null || die "Xfce não foi instalado; verifique a internet e os repositórios"
command -v firefox-esr >/dev/null || die "Firefox não foi instalado"

# ---------------------------------------------------------------- arquivos
say "Copiando arquivos do Lessa OS..."
cp -a "$HERE/rootfs/." /
chmod 755 /usr/local/bin/brisa-*
# Políticas e preferências do Firefox (sem telemetria, uBlock, mais leve com 4 GB).
if [ -d /usr/lib/firefox-esr ]; then
    mkdir -p /usr/lib/firefox-esr/distribution /usr/lib/firefox-esr/defaults/pref
    cp /etc/firefox/policies/policies.json /usr/lib/firefox-esr/distribution/
    cp /usr/share/brisa/firefox/brisa.js /usr/lib/firefox-esr/defaults/pref/brisa.js
fi
# Firefox como navegador padrão.
update-alternatives --set x-www-browser /usr/bin/firefox-esr >/dev/null 2>&1 || true

# ---------------------------------------------------------------- boot bonito
# Sem menu do GRUB e sem texto rolando: só o logo do Lessa até a tela de login.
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

# ---------------------------------------------------------------- programas AppImage
# Remove restos de programas que não fazem mais parte do Lessa (Falkon, AppImages e atalhos).
apt-get purge -y falkon >/dev/null 2>&1 || true
rm -f /usr/share/applications/brisa-logic-academy.desktop /usr/local/bin/brisa-abrir-appimage
rm -f /usr/share/applications/*[Nn]uvio*.desktop /usr/share/applications/*[Pp]apiro*.desktop /usr/share/applications/*[Ll]ogic*.desktop
# Apps instalados por Flatpak com esses nomes (ex.: Nuvio, Papiro, Logic Academy).
if command -v flatpak >/dev/null 2>&1; then
    for app in $(flatpak list --app --columns=application 2>/dev/null | grep -iE 'nuvio|papiro|papyrus|logic|gearlever'); do
        flatpak uninstall -y --noninteractive "$app" >/dev/null 2>&1 || true
    done
fi
for h in /home/*; do
    [ -d "$h" ] || continue
    rm -rf "$h/AppImages" "$h/.local/share/nuvio" "$h/.config/nuvio" "$h/.config/Nuvio" "$h/.local/share/papiro" "$h/.config/papiro" "$h/.config/Papiro"
    rm -rf "$h/.config/Logic Academy" "$h/.config/logic-academy" "$h/.local/share/Logic Academy" "$h/.local/share/logic-academy"
    rm -f "$h"/Downloads/*[Nn]uvio*  "$h"/Downloads/*[Pp]apiro* "$h"/Downloads/*[Ll]ogic*[Aa]cademy* "$h"/Downloads/*[Aa]pp[Ii]mage
    rm -f "$h"/Imagens/*[Nn]uvio* "$h"/Imagens/*[Pp]apiro* "$h"/Imagens/*[Ll]ogic*[Aa]cademy*
    rm -f "$h"/.local/share/applications/*[Nn]uvio*.desktop "$h"/.local/share/applications/*[Pp]apiro*.desktop "$h"/.local/share/applications/*[Ll]ogic*.desktop
    rm -f "$h"/Desktop/*[Nn]uvio*.desktop "$h"/Desktop/*[Pp]apiro*.desktop "$h"/Desktop/*[Ll]ogic*.desktop
done
# Remove o Gear Lever e o Synaptic, se estiverem instalados (não são mais usados).
flatpak uninstall -y --noninteractive it.mijorus.gearlever >/dev/null 2>&1 || true
apt-get purge -y synaptic >/dev/null 2>&1 || true

# ---------------------------------------------------------------- usuários
# Aplica o visual do Lessa em todos os usuários do notebook (os de /home).
say "Aplicando o visual nos usuários..."
for home in /home/*; do
    u="$(basename "$home")"
    id "$u" >/dev/null 2>&1 || continue
    [ "$(id -u "$u")" -ge 1000 ] || continue
    mkdir -p "$home/.config"
    cp -a /etc/skel/.config/. "$home/.config/"
    rm -f "$home/.config/brisa/primeiro-login-ok"
    # Remove atalhos antigos que não existem mais (dock e compositor de vidro)
    rm -f "$home/.config/autostart/brisa-dock.desktop" "$home/.config/autostart/brisa-picom.desktop"
    sed -i '/^EFEITOS=/d' "$home/.config/brisa/tema.conf" 2>/dev/null || true
    for g in video audio netdev plugdev sudo; do
        if getent group "$g" >/dev/null 2>&1; then usermod -aG "$g" "$u"; fi
    done
    chown -R "$u:$(id -gn "$u")" "$home/.config"
    say "  - $u"
done

# ---------------------------------------------------------------- idioma e teclado
sed -i 's/^# *pt_BR.UTF-8/pt_BR.UTF-8/' /etc/locale.gen
locale-gen >/dev/null
update-locale LANG=pt_BR.UTF-8

# ---------------------------------------------------------------- digital
# Digital desativada: o leitor 04e8:730a não tem driver no libfprint. Login e sudo usam só a senha.
if command -v pam-auth-update >/dev/null; then
    pam-auth-update --remove fprintd >/dev/null 2>&1 || true
fi

# ---------------------------------------------------------------- memória e energia
say "Configurando zram (swap comprimida em RAM, ideal para 4 GB)..."
printf 'ALGO=zstd\nPERCENT=50\nPRIORITY=100\n' > /etc/default/zramswap
sysctl -p /etc/sysctl.d/90-brisa.conf >/dev/null 2>&1 || true

# Deixa o NetworkManager cuidar do Wi-Fi (o instalador do Debian costuma
# configurá-lo em /etc/network/interfaces, o que impede o ícone de rede de funcionar).
if [ -f /etc/network/interfaces ] && grep -qE '^(auto|allow-hotplug|iface) +(wl|en|eth)' /etc/network/interfaces; then
    cp /etc/network/interfaces /etc/network/interfaces.antes-do-brisa
    printf 'auto lo\niface lo inet loopback\n' > /etc/network/interfaces
    warn "Wi-Fi passou para o NetworkManager: após reiniciar, conecte pelo ícone de rede perto do relógio."
fi

# ---------------------------------------------------------------- serviços
say "Ativando serviços..."
systemctl enable NetworkManager lightdm zramswap tlp >/dev/null 2>&1 || true
systemctl set-default graphical.target >/dev/null
# Desliga serviços e tarefas que não são usados e que gastam memória ou escrevem no eMMC.
for s in cups cups-browsed ModemManager bluetooth avahi-daemon packagekit apt-daily.timer apt-daily-upgrade.timer man-db.timer \
         e2scrub_all.timer e2scrub_reap.service dpkg-db-backup.timer systemd-pstore.service; do
    systemctl disable "$s" >/dev/null 2>&1 || true
done

say "Pronto! Reinicie com: sudo reboot"
say "Depois do login, para cadastrar a digital: Ctrl+Alt+T (terminal) e rode 'brisa-enroll-finger'."
say "Para checar o hardware: 'brisa-diagnostico'."
