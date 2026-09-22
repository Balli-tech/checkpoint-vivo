"""Grava o retrato mecanico do trabalho ANTES de qualquer compactacao.

Roda no hook `PreCompact`, tanto no automatico quanto no `/compact` manual.

Por que existe: o `PreCompact` executa um comando de shell, nao o agente. Ele
nao consegue pedir "escreva o checkpoint agora" nem injetar contexto — a
documentacao e explicita em que `additionalContext` nao vale para esse evento.
O que ele consegue e ler o transcript e o git, que e exatamente a parte do
checkpoint que nao depende de julgamento: onde o codigo esta e o que foi pedido.

A parte que depende de julgamento — o que foi decidido e descartado, o que
ficou pela metade — continua sendo escrita pelo agente, e quem mantem essa parte
fresca e o hook `Stop`.

Este script NUNCA apaga o texto escrito a mao: grava so entre as marcas.
"""

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from comum import (  # noqa: E402
    FIM,
    INICIO,
    le_evento,
    prepara_saida,
    projeto_do_evento,
    resolve_checkpoint,
)

BRASILIA = timezone(timedelta(hours=-3))


def git(projeto: Path, *args: str) -> str:
    try:
        saida = subprocess.run(
            ["git", *args],
            cwd=projeto,
            capture_output=True,
            text=True,
            timeout=15,
            encoding="utf-8",
            errors="replace",
        )
    except (OSError, subprocess.SubprocessError):
        return "(git indisponivel)"
    return (saida.stdout or "").strip() or "(vazio)"


def texto_da_mensagem(entrada: dict) -> str | None:
    """Texto de uma linha do transcript, ou None se nao for fala real.

    Resultado de ferramenta chega como `type: "user"` tambem, e e a maior parte
    do arquivo. Sem esse filtro o retrato viraria uma pilha de saida de comando.
    """
    if entrada.get("isSidechain"):
        return None
    # O harness injeta mensagens como `type: "user"` com `isMeta: true` para
    # coisa que ninguem digitou: feedback de hook Stop, "Continue from where
    # you left off.", corpo de skill, legenda de imagem, prompt de loop ou
    # agendamento reenviado. Medido em 21/09/2026: de 5.449 mensagens `user`
    # com texto, 948 tinham `isMeta`, e nenhuma delas era digitada pelo
    # usuario.
    if entrada.get("isMeta"):
        return None
    conteudo = (entrada.get("message") or {}).get("content")
    if isinstance(conteudo, str):
        bruto = conteudo
    elif isinstance(conteudo, list):
        pedacos = [
            b.get("text", "")
            for b in conteudo
            if isinstance(b, dict) and b.get("type") == "text"
        ]
        bruto = "\n".join(p for p in pedacos if p)
    else:
        return None

    bruto = bruto.strip()
    if not bruto:
        return None
    # Nada disso e pedido do usuario, e tudo isso chega como `type: "user"`:
    # eco de comando de barra, lembrete do sistema, legenda de imagem colada e
    # o resumo da compactacao anterior — que sozinho encheria o retrato inteiro.
    if bruto.startswith("<"):
        return None
    # Reserva para registro sem `isMeta` — o filtro acima ja pega a maioria.
    if bruto.startswith(
        (
            "[Image:",
            "Caveat: The messages below were generated",
            "This session is being continued from a previous conversation",
            "Stop hook feedback:",
            "Continue from where you left off.",
        )
    ):
        return None
    # Corpo de skill injetada entra no turno como se fosse fala do usuario.
    if "Base directory for this skill:" in bruto[:400]:
        return None
    return bruto


def conversa(transcript: str, quantos: int = 8) -> tuple[list[str], str]:
    caminho = Path(transcript) if transcript else None
    if not caminho or not caminho.exists():
        return [], ""

    pedidos: list[str] = []
    ultima_resposta = ""
    try:
        with caminho.open(encoding="utf-8", errors="replace") as arquivo:
            for linha in arquivo:
                linha = linha.strip()
                if not linha:
                    continue
                try:
                    entrada = json.loads(linha)
                except json.JSONDecodeError:
                    continue
                texto = texto_da_mensagem(entrada)
                if texto is None:
                    continue
                if entrada.get("type") == "user":
                    pedidos.append(texto)
                elif entrada.get("type") == "assistant":
                    ultima_resposta = texto
    except OSError:
        return [], ""

    return pedidos[-quantos:], ultima_resposta


def corta(texto: str, limite: int) -> str:
    texto = " ".join(texto.split())
    return texto if len(texto) <= limite else texto[:limite].rstrip() + "…"


def main() -> int:
    prepara_saida()
    evento = le_evento()
    projeto = projeto_do_evento(evento)
    checkpoint = resolve_checkpoint(projeto)
    gatilho = evento.get("trigger", "?")
    agora = datetime.now(BRASILIA).strftime("%d/%m/%Y, %H:%M")

    pedidos, resposta = conversa(evento.get("transcript_path", ""))

    linhas = [
        INICIO,
        "",
        "## Retrato automatico antes da compactacao",
        "",
        f"Gravado em {agora} (Brasilia) — gatilho `{gatilho}`. **Esta secao e",
        "reescrita pelo hook `PreCompact` a cada compactacao; nao editar a mao.**",
        "",
        "### Git no momento da compactacao",
        "",
        "```",
        git(projeto, "log", "-8", "--oneline"),
        "```",
        "",
        "Arquivos alterados e nao commitados:",
        "",
        "```",
        git(projeto, "status", "--short"),
        "```",
        "",
    ]

    if pedidos:
        linhas += ["### Ultimos pedidos do usuario, na ordem", ""]
        linhas += [f"{i}. {corta(p, 400)}" for i, p in enumerate(pedidos, 1)]
        linhas.append("")

    if resposta:
        linhas += [
            "### Ultima coisa que o agente disse ter feito",
            "",
            f"> {corta(resposta, 900)}",
            "",
        ]

    linhas.append(FIM)
    bloco = "\n".join(linhas)

    try:
        atual = checkpoint.read_text(encoding="utf-8") if checkpoint.exists() else ""
    except OSError:
        atual = ""

    if INICIO in atual and FIM in atual:
        antes = atual.split(INICIO)[0].rstrip()
        depois = atual.split(FIM, 1)[1].lstrip()
        novo = f"{antes}\n\n{bloco}\n\n{depois}".rstrip() + "\n"
    else:
        novo = f"{atual.rstrip()}\n\n{bloco}\n" if atual else bloco + "\n"

    try:
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        checkpoint.write_text(novo, encoding="utf-8")
    except OSError as erro:
        # Falha aqui nao pode barrar a compactacao: sair com codigo diferente de
        # 2 so registra o erro e deixa seguir.
        print(f"checkpoint-vivo/precompact: {erro}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
