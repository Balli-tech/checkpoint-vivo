"""Devolve o checkpoint ao contexto no inicio, no resume e depois de compactar.

Substitui o `cat` fixo que costuma ser escrito a mao no settings.json. Ganha
tres coisas por ser um script:

- resolve o caminho pelo `cwd` do evento, entao serve a qualquer projeto sem
  editar nada;
- avisa quando a memoria ficou orfa por renomeacao da pasta do projeto — o modo
  de falha mais silencioso que existe aqui;
- cobra o teto de tamanho, que e o que impede o arquivo de virar um custo maior
  que o beneficio.

Sai sempre com zero: hook de inicio de sessao que falha nao pode impedir a
sessao de comecar.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from comum import (  # noqa: E402
    le_evento,
    orfaos_provaveis,
    prepara_saida,
    projeto_do_evento,
    resolve_checkpoint,
    teto_em_bytes,
)


def main() -> int:
    prepara_saida()
    evento = le_evento()
    projeto = projeto_do_evento(evento)
    checkpoint = resolve_checkpoint(projeto)

    if not checkpoint.exists():
        orfaos = orfaos_provaveis(projeto)
        if orfaos:
            print(
                "AVISO — este projeto nao tem checkpoint, mas existe memoria "
                "num diretorio de slug parecido. A pasta do projeto pode ter "
                "sido renomeada, e o Claude Code passou a ler de um lugar novo "
                "e vazio. Verifique antes de concluir que nao ha memoria:"
            )
            for pasta in orfaos:
                print(f"  {pasta}")
        return 0

    try:
        texto = checkpoint.read_text(encoding="utf-8")
    except OSError as erro:
        print(f"checkpoint-vivo: nao consegui ler {checkpoint}: {erro}", file=sys.stderr)
        return 0

    teto = teto_em_bytes()
    tamanho = len(texto.encode("utf-8"))
    if teto and tamanho > teto:
        print(
            f"AVISO — o checkpoint esta com {tamanho // 1024} KB, acima do teto "
            f"de {teto // 1024} KB. Ele e lido inteiro a cada inicio de sessao, "
            "resume e compactacao, entao esse excesso sai do contexto util "
            "todas as vezes. Sinal de que virou diario em vez de estado: "
            "REESCREVA condensando, e mande o historico para um arquivo "
            "separado com prefixo `_historico_`, que hook nenhum le."
        )
        print()

    print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(main())
