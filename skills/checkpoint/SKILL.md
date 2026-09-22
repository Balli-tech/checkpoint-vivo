---
name: checkpoint
description: Grava onde o trabalho parou, para a próxima sessão retomar sem reconstruir nada. Use ao fim de cada bloco de trabalho concluído, quando o usuário pedir ("checkpoint", "salva onde paramos", "vou ter que sair"), ou quando o hook Stop cobrar.
---

# Checkpoint

Reescreve o estado do trabalho em disco para que a próxima sessão retome sem
reconstruir nada. Existe porque a janela de contexto compacta e a sessão acaba —
e o que se perde não é o código, que está no git, é a **intenção**: o que estava
sendo feito, por quê, e o que já foi decidido e descartado.

## Quando rodar

- **Ao concluir cada bloco de trabalho** (funcionalidade entregue, bug fechado).
  Este é o gatilho que vale, porque é observável de dentro da conversa.
- Quando o usuário pedir, com qualquer palavra.
- Quando o hook `Stop` devolver a cobrança — ele dispara ao detectar commit mais
  novo que o checkpoint.

**Não existe gatilho por tamanho de janela.** Você não tem como ler quanto da
janela já foi consumido; nenhuma ferramenta devolve esse número. Anunciar "está
na hora de compactar" é palpite com cara de medição — não faça. Quem cuida disso
é o `autoCompactWindow` do usuário, e o hook `SessionStart` traz o checkpoint de
volta depois. Com o checkpoint em dia ao fim de cada bloco, a compactação
automática nunca pega nada pela frente.

## O que fazer

**1. Confirme que o trabalho está no git.** Rode `git status --short`. Se houver
alteração relevante não commitada, commit antes — checkpoint que descreve código
que só existe numa máquina não serve para nada.

**2. Reescreva o arquivo inteiro.** Ele fica na pasta de memória do projeto
(`~/.claude/projects/<slug>/memory/`), e o próprio hook diz o caminho exato ao
cobrar. Estrutura:

- **Data e hora** da atualização, com fuso.
- **No ar**: o que foi entregue, com hash do commit e o que a implantação exigiu.
- **Em andamento**: o que estava sendo feito no momento, com arquivo e linha
  quando houver. Se nada estiver pela metade, **diga isso** — "nada em
  andamento" é informação; silêncio não é.
- **Decidido e descartado**: a alternativa considerada e por que não foi
  escolhida. É a parte que mais se perde e a mais cara de redescobrir, porque
  sem ela a sessão seguinte propõe de novo o que já foi rejeitado.
- **Pendências que só o usuário fecha**: o que está esperando decisão dele.

**3. Escreva fatos, não resumo de conversa.** "A cadência não dispara mensagem
sozinha, e isso é decisão de produto, não limitação" é checkpoint. "Discuti com
o usuário sobre disparo automático" não é.

**4. Reescreva, não acrescente.** Esta é a regra que mais custa caro quando
ignorada. Num projeto real o arquivo chegou a **97,5 KB e 1.348 linhas** — 25×
o segundo maior arquivo de memória — porque cada sessão foi somando ao invés de
condensar. Como ele era injetado inteiro a cada início de sessão, resume e
compactação, passou a consumir mais contexto do que economizava, e o app travava.
Hoje só o retrato automático fica de fora, e o `SessionStart` avisa acima de
9 KB: passando de uns 10.000 caracteres, o Claude Code troca tudo por uma
prévia de 2 KB.

> **Checkpoint é estado, não diário.** O que já entrou no ar está no git.

Se o histórico tiver valor, mova-o para um arquivo vizinho com prefixo
`_historico_`, que hook nenhum lê.

**5. Não toque no bloco entre as marcas `snapshot-automatico`.** Ele é reescrito
pelo hook `PreCompact` a cada compactação, com git log, arquivos pendentes e os
últimos pedidos do usuário. Editar à mão ali é trabalho que será sobrescrito.

**6. Aprendizado que vale além desta sessão vira memória separada.** Uma
armadilha da stack, uma preferência do usuário — grave arquivo próprio do tipo
certo e aponte no `MEMORY.md`. O checkpoint é volátil por natureza; será
reescrito.

## Depois de gravar

Diga em uma linha o que foi gravado. Não anuncie compactação, não sugira
`/compact` — é comando da interface e só entra na conversa se o usuário quiser
antecipar o gatilho dele.
