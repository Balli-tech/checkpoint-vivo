# checkpoint-vivo — instruções do projeto

Plugin para Claude Code que mantém em disco onde o trabalho parou e devolve isso
ao contexto sozinho, a cada início de sessão, resume e compactação. Três hooks
(`sessionstart`, `precompact`, `stop`) em `scripts/`, declarados em
`hooks/hooks.json`, mais a skill `checkpoint`.

## Como conferir o trabalho

Não há suíte de testes. O que existe, e é obrigatório antes de qualquer commit:

```bash
py -c "import json; json.load(open('hooks/hooks.json', encoding='utf-8')); print('ok')"
```

```bash
echo "" | py scripts/stop.py; echo "saiu com $?"
```

Repetir para `sessionstart.py` e `precompact.py`. Cada hook tem de sair **sem
traceback e com código 0** quando recebe entrada vazia.

Por que isso importa mais aqui do que num projeto comum: **um hook que quebra
quebra a sessão inteira do Claude Code**, em todos os projetos que tenham o
plugin instalado, e o sintoma aparece longe da causa. Um `stop.py` que estoura
exceção transforma "terminei a tarefa" em erro na cara do usuário.

Teste de verdade é instalar o plugin e abrir uma sessão real em outro projeto —
o checkpoint do Mythraven é a cobaia natural, porque é o que mais roda.

## Cuidados

- Hook nunca deve escrever no repositório do usuário nem commitar nada. Ele
  escreve em `~/.claude/projects/<projeto>/memory/`, fora do git.
- O bloco entre as marcas `snapshot-automatico` do checkpoint é reescrito pelo
  `precompact.py`: nada além dele deve tocar ali.
- Nenhum hook pode ser lento. Ele roda em todo início de sessão; segundo perdido
  ali é segundo perdido sempre.
