#!/bin/bash
# Uso, parado en el clon del repo: lanzar.sh NOMBRE guion.json imagenes|borrador|todo CARPETA_DESTINO
set -euo pipefail
R=repos/TomasGervasoni/estampas-liturgicas/actions
antes=$(gh api "$R/workflows/corto.yml/runs?per_page=1" -q '.workflow_runs[0].id // 0')
gh api -X POST "$R/workflows/corto.yml/dispatches" -f ref=main -f "inputs[nombre]=$1" -F "inputs[guion]=@$2" -f "inputs[hasta]=$3"
id=$antes
for _ in $(seq 12); do sleep 5; id=$(gh api "$R/workflows/corto.yml/runs?per_page=1" -q '.workflow_runs[0].id // 0'); [ "$id" != "$antes" ] && break; done
[ "$id" != "$antes" ] || { echo "la corrida no arrancó"; exit 1; }
echo "corrida $id"
for _ in $(seq 50); do estado=$(gh api "$R/runs/$id" -q '.status+" "+(.conclusion//"")'); [[ $estado == completed* ]] && break; sleep 10; done
echo "$estado"
[[ $estado == completed* ]] || { echo "sigue corriendo: volvé a mirar runs/$id"; exit 0; }
trabajo=$(gh api "$R/runs/$id/jobs" -q '.jobs[0].id')
gh api "$R/jobs/$trabajo/logs" 2>/dev/null | grep -E "imagen |imágenes listas|video |falta animar|listo:|Voces|warning|Error" | cut -c30-330 | tail -40 || true
git fetch -q origin +cortos:refs/remotes/origin/cortos
mkdir -p "$4" && git archive origin/cortos | tar -x -C "$4"
ls "$4"
