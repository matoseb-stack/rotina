#!/usr/bin/env bash
# Instala o TeleMatos só para o seu usuário. Não precisa de senha nem de outros pacotes.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

python3 -c 'import sys, sqlite3; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || {
	echo "Falta o Python 3.9 ou mais novo. Rode: sudo apt-get install -y python3" >&2; exit 1; }

DADOS="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DADOS/telematos/app"
mkdir -p "$APP" "$DADOS/applications" "$HOME/.local/bin"
install -m644 analise.py banco.py catalogo.py catalogo.json engenheiro.py treino.py f1.py guia.py importar.py olho.py simulador.py telemetria.py pagina.html icone.svg "$APP/"
install -m755 telematos.py "$APP/"
ln -sfn "$APP/telematos.py" "$HOME/.local/bin/telematos"
cat > "$DADOS/applications/telematos.desktop" <<FIM
[Desktop Entry]
Type=Application
Name=TeleMatos
Comment=Grava, compara e comenta suas voltas
Exec="$APP/telematos.py"
Icon=$APP/icone.svg
Categories=Game;
FIM
# Tira o atalho e o programa de quando ele se chamava Voltas GT7. As voltas salvas ficam.
if [ -d "$DADOS/voltas-gt7/app" ]; then
	rm -rf "$DADOS/voltas-gt7/app" "$DADOS/applications/voltas-gt7.desktop" "$HOME/.local/bin/voltas-gt7"
fi
command -v espeak-ng >/dev/null || command -v spd-say >/dev/null || {
	echo "Para o engenheiro falar em voz alta, rode: sudo apt-get install -y espeak-ng"; }
echo "Pronto. Abra \"TeleMatos\" no menu de programas ou rode: ~/.local/bin/telematos"
