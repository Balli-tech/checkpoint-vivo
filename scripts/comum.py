"""Resolucao do caminho do checkpoint e leitura do evento do hook.

Compartilhado pelos tres hooks. Duas responsabilidades, ambas com armadilha
conhecida:

1. **Descobrir onde mora o checkpoint deste projeto.** O Claude Code guarda a
   memoria de cada projeto em `~/.claude/projects/<slug>/memory/`, onde o slug e
   o caminho absoluto com todo caractere nao-alfanumerico virado em hifen. Isso
   quer dizer que **renomear a pasta do projeto muda o slug e orfa a memoria**:
   o diretorio antigo continua no disco, cheio, e o novo nasce vazio. Ja
   aconteceu de verdade — uma pasta chamada `Relatório` virou `Relatórios`, o
   slug foi de `Relat-rio` para `Relat-rios`, e cinco memorias sumiram do
   contexto sem nenhum erro. Por isso `resolve_checkpoint` procura o vizinho
   antes de desistir.

2. **Ler o JSON que o Claude Code manda no stdin.** Parece trivial e nao e: no
   Windows, quando o PowerShell canaliza texto para um executavel nativo, ele
   prefixa um BOM (`\\ufeff`). O `json.load(sys.stdin)` cru morre ali, o hook sai
   com codigo zero e tudo parece ter funcionado — so que sem gatilho e sem
   transcript. Falha que so aparece abrindo o arquivo gerado.
"""

import json
import os
import re
import sys
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

NOME_PADRAO = "project_checkpoint_da_sessao.md"

INICIO = "<!-- snapshot-automatico:inicio -->"
FIM = "<!-- snapshot-automatico:fim -->"


def prepara_saida() -> None:
    """Forca stdout/stderr em UTF-8.

    Contraparte da leitura: no Windows a saida padrao tambem herda cp1252, e
    `print` de qualquer caractere fora dela — `→`, `—`, aspas curvas, emoji —
    levanta `UnicodeEncodeError`. Num hook isso e pior do que parece: o processo
    morre, o checkpoint nunca chega ao contexto, e o unico sinal e um traceback
    que ninguem esta olhando. Um travessao no texto derrubaria o plugin inteiro.
    """
    for canal in (sys.stdout, sys.stderr):
        try:
            canal.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


def le_evento() -> dict:
    """JSON do hook, lido como UTF-8 e tolerando BOM na frente.

    Le de `sys.stdin.buffer` e decodifica a mao de proposito. `sys.stdin.read()`
    usa o encoding da locale, que no Windows costuma ser cp1252 — e o Claude Code
    manda o evento em UTF-8. Todo caminho com acento chega deformado: `á`, que e
    `C3 A1` em UTF-8, vira os dois caracteres `Ã¡`. O `cwd` entao aponta para uma
    pasta que nao existe, o git some, e o plugin procura a memoria no lugar
    errado — tudo sem erro nenhum na tela. Em portugues, caminho com acento e o
    caso comum, nao a excecao.
    """
    try:
        cru = sys.stdin.buffer.read()
    except (OSError, ValueError, AttributeError):
        return {}
    try:
        bruto = cru.decode("utf-8")
    except UnicodeDecodeError:
        bruto = cru.decode("utf-8", errors="replace")
    bruto = bruto.lstrip("﻿").strip()
    if not bruto:
        return {}
    try:
        valor = json.loads(bruto)
    except (json.JSONDecodeError, ValueError):
        return {}
    return valor if isinstance(valor, dict) else {}


def slug_do_projeto(caminho: Path) -> str:
    """Mesma transformacao que o Claude Code aplica ao caminho do projeto.

    Todo caractere fora de [a-zA-Z0-9] vira hifen, um por caractere. Verificado
    contra cinco projetos reais, incluindo os com acento e pontuacao.

    A normalizacao NFC na frente nao e detalhe: `á` pode chegar como um unico
    caractere (NFC) ou como `a` + acento combinante (NFD), dependendo de quem
    entregou o caminho — o shell, o Python ou o proprio sistema de arquivos. As
    duas formas parecem identicas na tela e produzem slugs DIFERENTES: `Relatório`
    vira `Relat-rio` em NFC e `Relato-rio` em NFD. O Claude Code grava em NFC, e
    sem esta linha o plugin procuraria a memoria numa pasta que nao existe —
    justamente em caminho com acento, que em portugues e o caso comum.
    """
    return re.sub(r"[^a-zA-Z0-9]", "-", unicodedata.normalize("NFC", str(caminho)))


def _raiz_de_memorias() -> Path:
    return Path.home() / ".claude" / "projects"


def _conta_notas(pasta: Path) -> int:
    try:
        return sum(1 for f in pasta.glob("*.md") if f.name != "MEMORY.md")
    except OSError:
        return 0


SEMELHANCA_MINIMA = 0.9


def orfaos_provaveis(projeto: Path) -> list[Path]:
    """Pastas de memoria de slug PARECIDO com o atual e que tem conteudo.

    Serve so para avisar: se a pasta do projeto foi renomeada, a memoria antiga
    continua viva num slug vizinho e ninguem mais a carrega.

    A comparacao e por semelhanca do slug inteiro, nao por prefixo. Prefixo nao
    serve: como todos os projetos de uma pessoa costumam morar sob a mesma pasta
    (`D:\\PROJETOS CLAUDE\\...`), o prefixo comum e enorme e TODOS casariam —
    o aviso viraria ruido em toda sessao. Renomear a pasta final muda pouca
    coisa no slug, entao semelhanca alta e o sinal certo:
    `...-Relat-rio` contra `...-Relat-rios` passa de 0,97.
    """
    raiz = _raiz_de_memorias()
    if not raiz.is_dir():
        return []

    atual = slug_do_projeto(projeto)
    achados = []
    try:
        for pasta in raiz.iterdir():
            if pasta.name == atual or not pasta.is_dir():
                continue
            memoria = pasta / "memory"
            if not memoria.is_dir() or _conta_notas(memoria) == 0:
                continue
            razao = SequenceMatcher(None, atual, pasta.name).ratio()
            if razao >= SEMELHANCA_MINIMA:
                achados.append(memoria)
    except OSError:
        return []
    return achados


def resolve_checkpoint(projeto: Path) -> Path:
    """Caminho do arquivo de checkpoint deste projeto.

    `CHECKPOINT_DA_SESSAO` no ambiente vence tudo — e a saida para quem guarda
    a memoria em outro lugar. Fora isso, o nome do arquivo pode ser trocado pela
    opcao `arquivo` do plugin.
    """
    forcado = os.environ.get("CHECKPOINT_DA_SESSAO")
    if forcado:
        return Path(forcado)

    nome = os.environ.get("CLAUDE_PLUGIN_OPTION_ARQUIVO") or NOME_PADRAO
    return _raiz_de_memorias() / slug_do_projeto(projeto) / "memory" / nome


def projeto_do_evento(evento: dict) -> Path:
    bruto = evento.get("cwd") or os.environ.get("CLAUDE_PROJECT_DIR") or ""
    return Path(bruto) if bruto else Path.cwd()


def teto_em_bytes() -> int:
    """Teto de tamanho do checkpoint, em bytes. Zero desliga o aviso.

    O padrao caiu de 12 KB para 9 KB porque o teto de verdade nao e deste
    plugin, e sim do proprio Claude Code: ele so injeta a saida de um hook
    inteira ate uns 10.000 caracteres (o `length` do JavaScript); acima disso,
    grava a saida em arquivo e injeta so uma previa de 2 KB. Medido em
    21/09/2026 em 915 saidas de hook de 18 versoes (2.1.221 a 2.1.275): a
    maior que entrou inteira tinha 9.959 caracteres; a menor trocada pela
    previa, 10.013. Por que 9 KB: 9.216 bytes em UTF-8 sao no maximo 9.216
    caracteres, e sobram mais de 700 para o CRLF que o Windows poe no fim de
    cada linha impressa.
    """
    bruto = os.environ.get("CLAUDE_PLUGIN_OPTION_TETO_KB") or "9"
    try:
        return max(0, int(float(bruto))) * 1024
    except ValueError:
        return 9 * 1024
