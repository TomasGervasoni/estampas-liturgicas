#!/bin/bash
# Deja un capítulo terminado en la rama "serie", de donde sale solo. Uso: guardar.sh NNN
set -euo pipefail; N=$1; A=$(cd "$(dirname "$0")" && pwd)/episodios/$N; U=https://github.com/TomasGervasoni/estampas-liturgicas
for f in video.mp4 portada.jpg texto.txt episodio.json; do [ -s "$A/$f" ] || { echo "falta $f"; exit 1; }; done
[ "$(wc -m < "$A/texto.txt")" -le 2200 ] || { echo "texto demasiado largo"; exit 1; }
T=$(mktemp -d); cd "$T"; git init -q -b serie
if git ls-remote --exit-code $U serie >/dev/null 2>&1; then git fetch -q --depth 1 $U serie; git archive FETCH_HEAD | tar -x; fi
mkdir -p "$N"; cp "$A"/{video.mp4,portada.jpg,texto.txt,episodio.json} "$N/"
for d in [0-9][0-9][0-9]; do [ $((10#$d)) -ge $((10#$N - 3)) ] || rm -rf "$d"; done  # quedan solo los últimos
git add .; git -c user.name=Claude -c user.email=noreply@anthropic.com commit -qm "El Taller: capítulos listos"; git push -qf $U serie 2>/dev/null || true
[ "$(git ls-remote $U serie | cut -f1)" = "$(git rev-parse HEAD)" ] && echo "listo en la rama serie: $(ls -d [0-9]*/ | tr -d / | tr '\n' ' ')" || { echo "no se pudo subir"; exit 1; }
