# Central de chamados da SOS

Trabalho com suporte desde 1990 e aprendi uma coisa: chamado sem prazo
combinado vira discussão. Cliente acha que era urgente, suporte acha que
estava na fila, e ninguém tem registro.

Esta é a central de chamados da SOS - Smart OverDrive Solutions em versão
local: registra cliente, problema e prioridade, calcula o prazo de cada
prioridade, controla status sem pular etapa, guarda histórico de tudo e
avisa o que está vencendo ou vencido.

## Prazos por prioridade

- Crítica: 4 horas
- Alta: 8 horas
- Média: 24 horas
- Baixa: 72 horas

## Como usar

```bash
python3 chamados.py exemplo
python3 chamados.py abrir --cliente "Empresa" --titulo "Sistema fora do ar" --prioridade critica
python3 chamados.py status 1 em_atendimento
python3 chamados.py alertas
python3 chamados.py relatorio
```

O exemplo cria chamados fictícios, um deles já vencido de propósito, para ver
o alerta funcionando.

## Regras que o programa impõe

Status segue fluxo: aberto, em atendimento, aguardando cliente, resolvido,
fechado. Não dá para resolver chamado que ninguém atendeu, nem reabrir o que
foi fechado. Toda mudança entra no histórico com data e hora, porque suporte
sem registro vira palavra contra palavra.

Relatório mostra quantos foram resolvidos dentro do prazo. É o número que
cliente entende e que eu uso para saber se a operação está saudável.

## Cuidado com dado de cliente

Dado de cliente real nunca vai para o GitHub. O repositório guarda o programa
e exemplo fictício; banco de atendimento fica fora de pasta publicada, com
backup.

## Testes

```bash
python3 -m unittest discover -s testes -v
```
