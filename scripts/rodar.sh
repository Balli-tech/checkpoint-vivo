#!/bin/sh
# Chama um script Python do plugin com o interpretador que existir na maquina.
#
# Existe porque o nome do executavel do Python nao e o mesmo em todo lugar: no
# Windows costuma ser `py` (o launcher), no Linux e macOS `python3`, e em alguns
# ambientes so `python`. Um hook que chame um nome fixo funciona na maquina de
# quem escreveu e falha calado na de todo mundo — hook que falha nao aparece na
# conversa, so deixa de acontecer.
#
# Uso:  rodar.sh <script.py>
set -eu

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
alvo="$script_dir/$1"

for candidato in py python3 python; do
    if command -v "$candidato" >/dev/null 2>&1; then
        exec "$candidato" "$alvo"
    fi
done

echo "checkpoint-vivo: nenhum Python encontrado (tentei py, python3, python)" >&2
exit 1
