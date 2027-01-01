#!/usr/bin/env bash
# Instala o tela-ps5 em ~/.local/bin. Pede a senha só para instalar os pacotes do sistema.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

VERSAO=v1.10.1
COMMIT=f30da0aaeb96fc0026cc03683153f682352e7d7c
FONTE=build/chiaki-ng
DESTINO="$HOME/.local/bin"
SUDO=sudo
[ "$(id -u)" = 0 ] && SUDO=

if command -v apt-get >/dev/null; then
	$SUDO apt-get update
	$SUDO apt-get install -y build-essential cmake git pkg-config python3-protobuf python3-setuptools \
		protobuf-compiler libsdl2-dev libavcodec-dev libavformat-dev libavutil-dev libopus-dev libssl-dev \
		libjson-c-dev libminiupnpc-dev libevent-dev libpsl-dev
	# Intel: decodifica o vídeo na placa em vez do processador. Opcional.
	$SUDO apt-get install -y intel-media-va-driver || true
elif command -v dnf >/dev/null; then
	$SUDO dnf install -y gcc gcc-c++ make cmake git pkgconf python3-protobuf python3-setuptools \
		protobuf-compiler SDL2-devel 'pkgconfig(libavcodec)' 'pkgconfig(libavformat)' 'pkgconfig(libavutil)' \
		opus-devel openssl-devel json-c-devel miniupnpc-devel libevent-devel libpsl-devel
elif command -v pacman >/dev/null; then
	$SUDO pacman -S --needed --noconfirm base-devel cmake git python-protobuf python-setuptools protobuf \
		sdl2 ffmpeg opus openssl json-c miniupnpc libevent libpsl
else
	echo "Distribuição não reconhecida: instale as dependências à mão (veja a lista neste arquivo)." >&2
fi

if [ "$(git -C "$FONTE" rev-parse HEAD 2>/dev/null)" != "$COMMIT" ]; then
	rm -rf "$FONTE"
	git clone --quiet --depth 1 --branch "$VERSAO" https://github.com/streetpea/chiaki-ng.git "$FONTE"
	[ "$(git -C "$FONTE" rev-parse HEAD)" = "$COMMIT" ] || { echo "A versão baixada não confere." >&2; exit 1; }
fi
git -C "$FONTE" submodule --quiet update --init --depth 1 \
	third-party/nanopb third-party/jerasure third-party/gf-complete third-party/curl

cmake -S "$FONTE" -B build/obra -DCMAKE_BUILD_TYPE=Release \
	-DCMAKE_PROJECT_chiaki_INCLUDE="$PWD/alvo.cmake" \
	-DCHIAKI_ENABLE_GUI=OFF -DCHIAKI_ENABLE_CLI=OFF -DCHIAKI_ENABLE_TESTS=OFF \
	-DCHIAKI_ENABLE_SETSU=OFF -DCHIAKI_ENABLE_STEAMDECK_NATIVE=OFF -DCHIAKI_ENABLE_STEAM_SHORTCUT=OFF \
	-DCHIAKI_ENABLE_SPEEX=OFF -DCHIAKI_ENABLE_PI_DECODER=OFF -DCHIAKI_ENABLE_FFMPEG_DECODER=ON
cmake --build build/obra --target tela-ps5 -j"$(nproc)"

install -Dm755 build/obra/tela-ps5 "$DESTINO/tela-ps5"
install -Dm755 conta.py "$DESTINO/tela-ps5-conta"
ATALHO="${XDG_DATA_HOME:-$HOME/.local/share}/applications/tela-ps5.desktop"
mkdir -p "$(dirname "$ATALHO")"
cat > "$ATALHO" <<FIM
[Desktop Entry]
Type=Application
Name=Tela do PS5
Comment=Mostra a tela do PS5 numa janela
Exec="$DESTINO/tela-ps5"
Icon=video-display
Categories=Game;
FIM
echo
echo "Instalado em $DESTINO"
case ":$PATH:" in
	*":$DESTINO:"*) ;;
	*) echo "Abra um terminal novo antes de usar. Se o comando não for encontrado, rode:"
	   echo "  echo 'export PATH=\"\$HOME/.local/bin:\$PATH\"' >> ~/.bashrc && source ~/.bashrc" ;;
esac
