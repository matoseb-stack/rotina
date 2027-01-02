#!/usr/bin/env bash
# Instala o TeleMatos só para o seu usuário. Não precisa de senha.
# Baixa também a voz do engenheiro (uns 95 MB). Para ficar sem ela: ./instalar.sh --sem-voz
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

python3 -c 'import sys, sqlite3; sys.exit(sys.version_info < (3, 9))' 2>/dev/null || {
	echo "Falta o Python 3.9 ou mais novo. Rode: sudo apt-get install -y python3" >&2; exit 1; }

DADOS="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$DADOS/telematos/app"
mkdir -p "$APP" "$DADOS/applications" "$HOME/.local/bin"
install -m644 analise.py banco.py catalogo.py catalogo.json guias.py guias.json perguntas.py pistas.py recorde.py reinicio.py sessao.py tracados.json.gz LICENCAS.txt engenheiro.py treino.py f1.py guia.py importar.py olho.py simulador.py telemetria.py voz.py pagina.html icone.svg "$APP/"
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
if [ "${1:-}" != --sem-voz ]; then
	[ -e "$DADOS/telematos/voz/faber.onnx" ] || echo "Baixando a voz do engenheiro, uns 95 MB…"
	python3 "$APP/voz.py" faber || echo "O resto funciona. Para tentar de novo, rode este instalador outra vez."
	command -v paplay >/dev/null || command -v pw-play >/dev/null || command -v aplay >/dev/null || {
		echo "Para ouvir o engenheiro, falta um programa de som: sudo apt-get install -y alsa-utils"; }
fi
echo "Pronto. Abra \"TeleMatos\" no menu de programas ou rode: ~/.local/bin/telematos"
