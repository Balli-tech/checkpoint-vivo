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
    FIM,
    INICIO,
    le_evento,
    orfaos_provaveis,
    prepara_saida,
    projeto_do_evento,
    resolve_checkpoint,
    teto_em_bytes,
)

AVISO_BLOCO_AUTOMATICO = (
    "_(o retrato automatico da ultima compactacao continua no arquivo, entre "
    "as marcas `snapshot-automatico`, e nao e injetado aqui)_"
)


def sem_bloco_automatico(texto: str) -> str:
    """Texto do checkpoint sem o bloco `snapshot-automatico`, para injetar.

    Esse bloco e reescrito pelo `precompact.py` a cada compactacao e e
    justamente a parte que mais cresce (git log, arquivos pendentes, ultimos
    pedidos) — e a que menos precisa voltar ao contexto toda sessao, porque
    descreve o que ja esta no git, nao uma decisao que se perderia. Ele
    continua no arquivo para quem quiser abrir e ler; aqui vira uma linha so.

    Marca ausente ou sem par: devolve o texto como esta, sem mexer.
    """
    if INICIO not in texto or FIM not in texto:
        return texto
    antes, resto = texto.split(INICIO, 1)
    if FIM not in resto:
        return texto
    _, depois = resto.split(FIM, 1)
    return f"{antes.rstrip()}\n\n{AVISO_BLOCO_AUTOMATICO}\n\n{depois.lstrip()}".strip() + "\n"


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

    injetado = sem_bloco_automatico(texto)

    # O teto mede o que de fato e injetado, nao o arquivo em disco — o bloco
    # automatico pode crescer sem disparar o aviso, porque ele nem chega aqui.
    teto = teto_em_bytes()
    tamanho = len(injetado.encode("utf-8"))
    if teto and tamanho > teto:
        # Em bytes: arredondar para KB dava "9 KB, acima do teto de 9 KB".
        tam, lim = (f"{n:,}".replace(",", ".") for n in (tamanho, teto))
        print(
            f"AVISO — o texto injetado tem {tam} bytes, acima do teto de "
            f"{lim} ({teto // 1024} KB). Isso importa porque, acima de uns "
            "10.000 caracteres, o Claude Code troca a saida deste hook inteira "
            "por uma previa de 2 KB — nao e so contexto desperdicado, e "
            "conteudo que some antes de chegar. Sinal de que virou diario em "
            "vez de estado: REESCREVA condensando, e mande o historico para um "
            "arquivo separado com prefixo `_historico_`, que hook nenhum le."
        )
        print()

    print(injetado)
    return 0


if __name__ == "__main__":
    sys.exit(main())
