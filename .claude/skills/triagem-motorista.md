---
name: triagem-motorista
description: Transforma a conversa ou a ligacao com um motorista profissional em triagem util - vinculo, jornada, verbas candidatas com a prova de cada uma, gatilhos de prescricao e o que ainda falta perguntar.
---

# Triagem de caso de motorista profissional

Use quando chegar uma conversa de WhatsApp, a transcricao de uma ligacao ou um relato solto
sobre um caminhoneiro que quer entrar com acao.

## Como fazer
1. Se houver arquivo, prefira rodar o que ja existe:
   `python COMERCIAL/main.py qualificar "arquivo.txt"` (lead) ou
   `python CONTRATACAO/main.py novo ...` (ja fechou).
2. Se for analise direta no chat, siga a mesma ordem do relatorio:

- **Vinculo**: empresa, funcao, admissao, saida, motivo, registro em CTPS, salario (e o que vinha por fora).
- **Jornada**: horario tipico, dias por semana, como a empresa controlava (rastreador, diario de bordo,
  tacografo), tempo de espera para carga e descarga, intervalos, descanso de 35h em viagem longa,
  noturno, domingos, pernoite.
- **Verbas candidatas**: so o que os FATOS sustentam, cada uma com a prova que existe hoje e a forca
  (FORTE / MEDIA / FRACA). Verba sem fato e sem prova vira pergunta, nao vira pedido.
- **Gatilhos**: prescricao bienal (saiu ha mais de 2 anos?), FGTS travado, CTPS sem baixa,
  cliente ainda na empresa, testemunha prestes a sair.
- **Gaps**: o que falta perguntar, em perguntas curtas, do jeito que se fala ao telefone.

## Regras
- Nunca inventar empresa, data, valor, horario ou testemunha. Faltou: `[CONFERIR: o que falta]`.
- Jornada relatada "mais ou menos" entra como media, nunca como numero exato.
- Nao citar jurisprudencia que nao esteja em `BASE_CONHECIMENTO/DNA_PECAS.md`.
- Nao estimar valor de condenacao.
- Quem decide se o escritorio pega o caso e o Dr. Alvaro; a triagem organiza, nao recusa.
