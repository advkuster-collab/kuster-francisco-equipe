# Produto gestante: o fluxo de ponta a ponta

Ação trabalhista da empregada gestante que **pediu demissão sem a assistência do sindicato** ou foi
**dispensada grávida** (inclusive no fim do contrato de experiência). A tese, o perfil e as copys
estão no Drive: `19. DIGITAL > 004 - Campanha gestantes`.

## Linha do tempo da lead

| # | O que acontece | Quem faz | Status no sistema | Coluna no CRM | Drive | ADVBOX |
|---|---|---|---|---|---|---|
| 1 | Lead clica no anúncio e chama no WhatsApp do produto | lead | `NOVO` | AGUARDANDO | - | - |
| 2 | IA se apresenta e faz até ~7 perguntas (como saiu, quando, grávida na saída, carteira, sindicato, empresa) | IA | `QUALIFICANDO` | ATENDIMENTO IA | - | - |
| 3a | Fora do perfil claro (engravidou depois, mais de 2 anos) → agradece e encerra | IA | `DESQUALIFICADA` | PERDIDO | - | - |
| 3b | Caso que exige gente (justa causa, temporária, acordo, prazo perto de vencer, sem carteira, pedido de humano) → avisa a equipe e para | IA → equipe | `HUMANO` | LIGAR | - | - |
| 4 | No perfil → o **sistema** manda a condição de honorários aprovada | IA + código | `QUALIFICANDO` | ATENDIMENTO IA | - | - |
| 5 | Ela aceita → IA pede nome, nacionalidade, estado civil, CPF, endereço com CEP e nome da empresa, confere o CPF e pede confirmação | IA | `COLETANDO_DADOS` | ATENDIMENTO IA | - | - |
| 6 | Sistema cria a pasta `NOME COMPLETO - TELEFONE`, gera a procuração + CH, converte em PDF, cria no Autentique (pasta PROC - GESTANTES) e manda o link com o passo a passo | código | `CONTRATO_ENVIADO` | AG ASSINATURA | pasta criada; procuração em `00 CONTRATACAO` | - |
| 7 | Assinou (webhook do Autentique, ou conferência a cada 10 min) → PDF assinado vai para a pasta; IA pede os documentos; equipe recebe aviso | código | `AG_DOCS` | AG DOCS | `PROCURAÇÃO ... (ASSINADO).pdf` | - |
| 8 | Cada foto/PDF que chega é identificada pela IA e salva na subpasta certa; a IA diz o que falta. Lembretes em 24h, 48h, 4 e 7 dias | IA + código | `AG_DOCS` | AG DOCS | `01`…`08` | - |
| 9 | Obrigatórios completos → conversa salva em `09 ATENDIMENTO`; Ana recebe o aviso | código | `FAZER_INICIAL` | FAZER INICIAL | `09 ATENDIMENTO (CONVERSA COM A IA)` | - |
| 10 | Ana faz a inicial pelo Claude (POP 3), Bruna revisa (REVISÃO F), Ana protocola | equipe | `FAZER_INICIAL` | REVISÃO F → PROTOCOLAR | `10 PECAS`, `11 PROTOCOLOS` | - |
| 11 | `python GESTANTE/main.py protocolado <tel> <nº CNJ> --enviar` → cliente (origem DIG TRAB - GESTANTE) + processo (fase Judicial) | Ana | `PROTOCOLADO` | SETOR OPERACIONAL | - | **cadastrado** |
| 12 | Mensagem /protocolada pelo número do Operacional | Ana | - | - | - | - |

Colunas REVISÃO e INICIAL continuam com a regra do Dr. Álvaro: **ficam vazias**, conferência diária pela manhã.

## Regras que o código garante (não dependem da IA)

- Proposta só sai com `HONORARIOS` confirmado; o percentual é escrito pelo código.
- Contrato só é gerado depois da proposta apresentada e com todos os dados; CPF com dígito errado volta para a IA pedir de novo.
- Antes de gerar o contrato o código confere de novo: cenário, vínculo, sindicato, gravidez na saída, advogado anterior e **prazo de 2 anos** (a partir de 20 meses vai para a equipe).
- Documento com `[PREENCHER]`/`[CONFERIR]` não vai para o Autentique: a lead recebe "a equipe confere e te manda o link" e a equipe é avisada.
- `FECHAMENTO['aprovar_contrato_antes_de_enviar'] = True` faz cada procuração esperar um `aprovar <tel>` (bom para a primeira semana).
- Equipe respondeu pelo celular do produto → a IA para de responder aquela lead (`retomar` devolve).
- Lembrete só entre 8h e 20h e nunca mais de um por vez.

## Pastas

```
004 - Campanha gestantes/002 - Clientes/NOME COMPLETO - 5547.../
    00 CONTRATACAO                       procuração + CH (.docx, .pdf, ASSINADO.pdf)
    01 DOCUMENTOS PESSOAIS               RG/CPF ou CNH            (obrigatório)
    02 COMPROVANTE DE ENDERECO                                    (obrigatório)
    03 CTPS E CONTRATO                   CTPS digital              (obrigatório)
    04 RESCISAO E PEDIDO DE DEMISSAO     TRCT, carta de pedido/aviso de dispensa
    05 GRAVIDEZ - EXAMES E CERTIDAO      ultrassom com idade gestacional ou certidão (obrigatório)
    06 HOLERITES   07 FGTS   08 CONVERSAS COM A EMPRESA
    09 ATENDIMENTO (CONVERSA COM A IA)   substitui a transcrição da ligação no POP 3
    10 PECAS   11 PROTOCOLOS
```

## CRM

O CRM do escritório (GrapeCRM) ainda não recebe este espelho. O sistema grava `SAIDA/gestante/crm.json` e, com
`CRM_WEBHOOK_URL` no `.env`, faz um POST a cada mudança de coluna (formato em `GESTANTE/crm.py`).
Até existir o endpoint, o `painel` mostra a coluna de cada lead para mover a mão.

## Ligar

Roteiro completo de implantação, com quem faz o quê: `docs/IMPLANTACAO_GESTANTE.md`.

1. `python GESTANTE/main.py modelo` → revisar o texto da procuração + CH.
2. `python GESTANTE/main.py simular --exemplo --honorarios 30` → ver a conversa inteira (precisa da chave da Anthropic).
3. Preencher o que `pendencias` mostra.
4. `servidor` (modo sombra) por alguns dias, comparando com o atendimento manual.
5. `servidor --enviar` e `webhook https://SEU-SERVIDOR`; cadastrar no Autentique a URL que o comando mostra.
