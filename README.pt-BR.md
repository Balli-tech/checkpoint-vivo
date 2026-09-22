# checkpoint-vivo

*[English](README.md)*

Plugin para Claude Code que mantém em disco **onde o trabalho parou** e devolve
isso ao contexto sozinho — a cada início de sessão, resume e compactação.

O problema que ele resolve não é perder código: código está no git. É perder a
**intenção** — o que estava sendo feito, por quê, e principalmente o que já foi
decidido e descartado. Sem isso, a sessão seguinte propõe de novo o que você já
rejeitou, e você paga contexto relendo transcript atrás da resposta.

## O que ele faz

Três hooks e uma skill:

| Hook | Quando | O que faz |
|---|---|---|
| `SessionStart` | início, resume, pós-compactação | Injeta o checkpoint no contexto, sem o bloco `snapshot-automatico` (esse fica só no arquivo). Avisa se o texto injetado passou do teto ou se a memória do projeto ficou órfã. |
| `PreCompact` | antes de compactar (auto ou `/compact`) | Grava sozinho um retrato mecânico: `git log`, arquivos não commitados, últimos pedidos do usuário e a última coisa que o agente disse ter feito. |
| `Stop` | fim de cada turno | Se houver commit mais novo que o checkpoint, devolve a conversa ao agente pedindo que atualize. |

A skill `checkpoint` ensina o agente a escrever a parte que depende de
julgamento. O hook cuida da parte mecânica. As duas metades não se misturam: o
retrato automático vive entre marcas HTML e **nunca sobrescreve texto humano**.

## Por que o gatilho é o commit, e não o tamanho da janela

Porque o agente não consegue ler quanto da janela já foi consumido — nenhuma
ferramenta devolve esse número. Qualquer skill que diga "quando a janela passar
de 50%, faça X" está pedindo um palpite com cara de medição.

Commit, por outro lado, é observável. Onde a regra do projeto é commitar ao
fechar um bloco de trabalho, "existe commit mais novo que o checkpoint" quer
dizer exatamente "existe bloco fechado ainda não registrado".

## Instalação

Pelo marketplace da BalliTech — adicione uma vez:

```bash
claude plugin marketplace add Balli-tech/ballitech-claude-plugins
```

```bash
claude plugin install checkpoint-vivo@ballitech
```

Ou por clone direto, sem marketplace. Global, valendo em todos os projetos:

```bash
git clone https://github.com/Balli-tech/checkpoint-vivo ~/.claude/skills/checkpoint-vivo
```

Ou só num projeto, a partir da raiz dele:

```bash
git clone https://github.com/Balli-tech/checkpoint-vivo .claude/skills/checkpoint-vivo
```

**Reinicie a sessão depois** — hooks são lidos na inicialização, então nada
acontece até você reabrir.

Requisitos: Python 3.10+ disponível como `py`, `python3` ou `python`. Sem
dependência externa nenhuma.

## Configuração

Opcional, perguntada ao habilitar o plugin:

| Opção | Padrão | Para quê |
|---|---|---|
| `teto_kb` | `9` | Acima disso, o plugin avisa que o texto injetado virou diário. `0` desliga. |
| `arquivo` | `project_checkpoint_da_sessao.md` | Nome do arquivo na pasta de memória do projeto. |

A variável de ambiente `CHECKPOINT_DA_SESSAO` sobrepõe o caminho inteiro.

### O teto de 9 KB não é palpite

Este plugin nasceu de um projeto onde o checkpoint chegou a **97,5 KB e 1.348
linhas** — 25× o segundo maior arquivo de memória — porque cada sessão
*acrescentava* em vez de reescrever. Como ele era injetado inteiro toda vez
que a sessão começava, passou a custar mais contexto do que economizava, e o
app começou a travar e reiniciar.

O número exato do padrão vem de um teto alheio ao plugin: o próprio Claude
Code **só injeta a saída de um hook inteira até uns 10.000 caracteres** (o
`length` do JavaScript). Acima disso, grava a saída em arquivo e injeta só uma
prévia de 2 KB — o resto não chega ao contexto, avisado ou não. Medido em
21/09/2026, em 915 saídas de hook de 18 versões (`2.1.221` a `2.1.275`): a
maior que entrou inteira tinha 9.959 caracteres; a menor já trocada pela
prévia, 10.013. Por isso o padrão é 9 KB: 9.216 bytes em UTF-8 são no máximo
9.216 caracteres, e sobram mais de 700 para o CRLF que o Windows põe no fim de
cada linha.

> **Checkpoint é estado, não diário.** O que já entrou no ar está no git.

### O `SessionStart` não injeta mais o bloco automático

O retrato que o `PreCompact` escreve entre as marcas `snapshot-automatico`
continua sendo gravado no arquivo, mas o `SessionStart` deixou de
devolvê-lo ao contexto: no lugar do bloco, injeta uma linha avisando que ele
está ali, entre as marcas, para quem quiser abrir e ler. Marca ausente ou sem
par, o arquivo é injetado como está.

O motivo é o mesmo teto do Claude Code descrito acima: esse retrato (git log,
arquivos pendentes, últimos pedidos) é justamente a parte que mais cresce, e a
que menos precisa voltar ao contexto toda sessão, porque descreve o que já
está no git, não uma decisão que se perderia. O teto de tamanho agora mede o
texto que de fato é injetado, não o arquivo em disco.

## Detalhe que cabe saber

O plugin descobre sozinho onde fica a memória do projeto, derivando o slug do
caminho como o Claude Code faz: todo caractere fora de `[a-zA-Z0-9]` vira hífen.

Uma consequência disso morde de vez em quando: **renomear a pasta do projeto
muda o slug e orfana a memória.** O diretório antigo continua no disco, cheio, e
o novo nasce vazio — sem erro nenhum. Aconteceu de verdade: uma pasta `Relatório`
virou `Relatórios`, o slug foi de `Relat-rio` para `Relat-rios`, e cinco
memórias sumiram do contexto por semanas.

Por isso o `SessionStart` avisa quando não encontra checkpoint mas existe uma
pasta de memória com slug muito parecido.

## Três armadilhas de Windows que já estão resolvidas aqui

Caso você vá escrever hooks próprios, estas três custam tempo:

1. **stdin não é UTF-8.** O Claude Code manda o evento em UTF-8, mas
   `sys.stdin.read()` usa a locale — cp1252 no Windows. Todo caminho com acento
   chega deformado (`á` vira `Ã¡`), o `cwd` aponta para lugar nenhum e nada
   funciona, sem erro na tela. Leia de `sys.stdin.buffer` e decodifique à mão.
2. **stdout também não é.** Um `print` de `→` ou `—` levanta
   `UnicodeEncodeError` e mata o hook. Reconfigure para UTF-8.
3. **PowerShell prefixa BOM** ao canalizar texto para executável nativo, e
   `json.loads` morre nele. Um `lstrip("﻿")` resolve.

## Licença

MIT.
