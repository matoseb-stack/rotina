#!/usr/bin/env bash
# Instala o Voltas GT7 só para o seu usuário. Não precisa de senha nem de outros pacotes.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

python3 -c 'import sys, sqlite3; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || {
	echo "Falta o Python 3.9 ou mais novo. Rode: sudo apt-get install -y python3" >&2; exit 1; }

DADOS="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DADOS/voltas-gt7/app"
mkdir -p "$APP" "$DADOS/applications" "$HOME/.local/bin"
install -m644 analise.py banco.py simulador.py telemetria.py pagina.html icone.svg "$APP/"
install -m755 voltas.py "$APP/"
ln -sfn "$APP/voltas.py" "$HOME/.local/bin/voltas-gt7"
cat > "$DADOS/applications/voltas-gt7.desktop" <<FIM
[Desktop Entry]
Type=Application
Name=Voltas GT7
Comment=Grava e compara suas voltas no Gran Turismo 7
Exec="$APP/voltas.py"
Icon=$APP/icone.svg
Categories=Game;
FIM
echo "Pronto. Abra \"Voltas GT7\" no menu de programas ou rode: ~/.local/bin/voltas-gt7"
