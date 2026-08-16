"""Mantem o checkpoint ESCRITO fresco, sem o usuario precisar pedir.

Roda no hook `Stop`, ao fim de cada turno do agente. Se houver commit novo desde
a ultima vez que o checkpoint foi gravado, devolve a conversa ao agente com a
instrucao de atualizar o arquivo.

O gatilho e o COMMIT, e nao o tamanho da janela de contexto, por um motivo
simples: **o agente nao tem como ler quanto da janela ja foi consumido** —
nenhuma ferramenta devolve esse numero. Commit, sim, e observavel. Onde a regra
do projeto e commitar ao fechar um bloco de trabalho, "tem commit mais novo que
o checkpoint" quer dizer "tem bloco fechado ainda nao registrado".

`stop_hook_active` e a trava contra laco: quando o agente ja esta continuando
por causa deste hook, ele nao bloqueia de novo. No pior caso o turno rende uma
continuacao, nunca duas.
"""

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from comum import le_evento, prepara_saida, projeto_do_evento, resolve_checkpoint  # noqa: E402


def instrucao(checkpoint: Path) -> str:
    return (
        "Ha commit mais novo que o checkpoint da sessao — ou seja, um bloco de "
        f"trabalho fechou e nao foi registrado. Atualize agora `{checkpoint}` "
        "seguindo a skill `checkpoint`: hash e o que entrou no ar, o que ficou "
        "pela metade, e o que foi decidido E DESCARTADO (essa e a parte que se "
        "perde na compactacao). Carregue as pendencias antigas que continuam "
        "abertas. NAO mexa no bloco entre as marcas `snapshot-automatico` — ele "
        "e reescrito por outro hook. Nao commite o arquivo (ele mora fora do "
        "repositorio) e responda ao usuario com uma linha so dizendo que o "
        "checkpoint foi atualizado."
    )


def epoca_do_ultimo_commit(projeto: Path) -> int | None:
    try:
        saida = subprocess.run(
            ["git", "log", "-1", "--format=%ct"],
            cwd=projeto,
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if saida.returncode != 0:
        return None
    try:
        return int((saida.stdout or "").strip())
    except ValueError:
        return None


def main() -> int:
    prepara_saida()
    evento = le_evento()
    if not evento:
        return 0

    if evento.get("stop_hook_active"):
        return 0

    projeto = projeto_do_evento(evento)
    commit = epoca_do_ultimo_commit(projeto)
    # Sem git, ou repositorio sem commit nenhum: nao ha gatilho observavel.
    # Melhor ficar quieto do que cobrar checkpoint a cada turno.
    if commit is None:
        return 0

    checkpoint = resolve_checkpoint(projeto)
    # Checkpoint que nunca existiu conta como infinitamente velho.
    try:
        gravado = checkpoint.stat().st_mtime if checkpoint.exists() else 0.0
    except OSError:
        gravado = 0.0

    if commit <= gravado:
        return 0

    json.dump({"decision": "block", "reason": instrucao(checkpoint)}, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main())
