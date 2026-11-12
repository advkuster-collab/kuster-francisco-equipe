---
name: procuracao-contrato-honorarios
description: Gera Procurações e Contratos de Honorários Advocatícios (CH) da Küster & Francisco Advocacia e Consultoria Jurídica, já com o timbre oficial do escritório (cabeçalho com brasão K&F e sócios, rodapé com contato) embutido no documento. Use sempre que Alvaro pedir para "fazer/gerar/elaborar uma procuração", "fazer/gerar um contrato de honorários", "CH", "preparar os documentos de um cliente novo" ou qualquer petição/documento inicial de atendimento de cliente. O Contrato de Honorários tem dois padrões (simples, de 1 página, e completo, com cláusulas detalhadas) — SEMPRE pergunte qual dos dois o usuário quer antes de gerar, mesmo que ele não tenha mencionado a diferença.
---

# Procuração e Contrato de Honorários (CH) — Küster & Francisco

Esta skill gera os dois documentos que abrem praticamente todo atendimento do
escritório: a Procuração (mandato "ad judicia et extra") e o Contrato de
Prestação de Serviços e Honorários Advocatícios (CH). Os três modelos em
`assets/` já têm o timbre oficial do escritório fixo no cabeçalho e no
rodapé — a mesma imagem usada em todos os documentos reais do escritório —
então NUNCA edite, apague ou substitua o cabeçalho/rodapé desses arquivos.
Toda a edição acontece apenas no corpo do texto.

## Templates disponíveis

| Arquivo | Uso |
|---|---|
| `assets/procuracao.docx` | Procuração padrão (poderes gerais "ad judicia et extra" + objeto específico do caso) — **modelo oficial validado por Alvaro em 19/08/2026** |
| `assets/contrato_honorarios_simples.docx` | CH enxuto, ~1 página, 6 cláusulas numeradas — para casos simples/pontuais |
| `assets/contrato_honorarios_completo.docx` | CH extenso, 13 cláusulas detalhadas (objeto, honorários, despesas, terceiros, rescisão, inadimplemento com cláusula de penhora, foro) — para casos de maior complexidade, valor ou risco |

## Passo 1 — Descubra o que gerar

Se o pedido já deixa claro que é só a procuração, siga para o Passo 2.

Se envolver Contrato de Honorários (CH), **pergunte sempre qual dos dois
padrões usar antes de montar o documento** — mesmo que o usuário pareça
apressado ou já tenha passado os dados do cliente. Os dois padrões existem
porque o escritório os usa para situações diferentes (caso simples e rápido
vs. caso mais complexo que merece cláusulas de proteção adicionais), e gerar
o errado significa refazer o trabalho depois. Pergunta sugerida:

> "Para o contrato de honorários, uso o modelo simples (1 página, direto ao
> ponto) ou o completo (cláusulas detalhadas de despesas, rescisão,
> inadimplemento e penhora)?"

## Passo 2 — Colete os dados reais

Nunca invente dados do cliente ou do caso. Pergunte ao usuário o que faltar.
Dados típicos necessários:

**Para a Procuração e para o CH**, sobre a pessoa (outorgante/contratante):
nome completo, nacionalidade, estado civil, profissão, CPF (e RG, se
fornecido), endereço completo (rua, número, bairro, cidade/UF, CEP).

**Objeto do mandato/contrato**: qual é a causa, processo ou providência —
redija essa parte no mesmo tom direto e formal dos exemplos reais do
escritório, por exemplo "REPRESENTÁ-LO NA AÇÃO N. ...", "PARA PROMOVER AÇÃO
DE ...", "PARA PROMOVER NOTIFICAÇÃO EXTRAJUDICIAL EM FACE DE ...". No CH
completo, a Cláusula 01 pode listar mais de um item (o escritório às vezes
lista várias frentes de atuação no mesmo contrato).

**Honorários** (só para o CH): valor fixo, percentual de êxito, parcelamento
e forma de pagamento (PIX é comum), conforme o que o usuário informar — não
arbitre valores.

**Data**: use a data de hoje por extenso, salvo indicação contrária.

## Passo 3 — Preencha o template

Use o script `scripts/fill_template.py`, que substitui os placeholders
`{{...}}` run a run sem tocar no cabeçalho/rodapé (onde vive o timbre):

```bash
python3 scripts/fill_template.py assets/procuracao.docx saida/procuracao_<cliente>.docx '{
  "{{NOME_OUTORGANTE}}": "NOME EM CAIXA ALTA",
  "{{NACIONALIDADE}}": "brasileiro | brasileira",
  "{{ESTADO_CIVIL}}": "...",
  "{{PROFISSAO}}": "...",
  "{{O_A}}": "o | a",
  "{{CPF}}": "...",
  "{{RG_SE_HOUVER}}": ", portador(a) do RG n. ..." ,
  "{{ENDERECO_COMPLETO}}": "...",
  "{{OBJETO_ESPECIFICO}}": "PARA REPRESENTAR OS INTERESSES DO OUTORGANTE NO PROCESSO N. ...",
  "{{DATA_POR_EXTENSO}}": "..."
}'
```

### Regras fixas da Procuração (não alterar)

O `assets/procuracao.docx` reproduz exatamente o modelo aprovado por Alvaro.
**Só se altera o objeto e a qualificação do outorgante** — todo o resto
(texto dos poderes, qualificação dos outorgados, timbre, margens, fonte,
negritos, espaçamentos) permanece intacto. Especificações do modelo:

- Fonte **Verdana 11** em todo o corpo; página A4.
- Margens: **esquerda 2,75 cm, direita 1,75 cm, superior 3,25 cm, inferior
  2,80 cm**; cabeçalho e rodapé a 1,25 cm da borda.
- Espaçamento depois dos parágrafos: 12 pt (títulos/qualificações), 18 pt
  (parágrafo dos poderes), 30 pt (data, antes da linha de assinatura);
  entrelinhas simples.
- Alinhamento: "PROCURAÇÃO" **centralizado e em negrito**; qualificações e
  parágrafo dos poderes **justificados**; data, linha de assinatura e nome
  do outorgante **centralizados**.
- Em **negrito**: o título "PROCURAÇÃO"; "OUTORGANTE(S): NOME DO CLIENTE";
  "OUTORGADOS: KÜSTER E FRANCISCO ADVOCACIA E CONSULTORIA JURÍDICA";
  "ALVARO KÜSTER"; "RITA GRACIANI FRANCISCO AQUINO"; a frase final
  "E, EM ESPECIAL, <objeto>." (em CAIXA ALTA); e o nome do outorgante sob a
  linha de assinatura. O restante em texto normal.

### Concordância de gênero

A qualificação do outorgante deve ser flexionada conforme o sexo do cliente:

| Campo | Homem | Mulher |
|---|---|---|
| `{{NACIONALIDADE}}` | brasileiro | brasileira |
| `{{ESTADO_CIVIL}}` | solteiro, casado, divorciado, viúvo | solteira, casada, divorciada, viúva |
| `{{O_A}}` | `o` (inscrit**o** / domiciliad**o**) | `a` (inscrit**a** / domiciliad**a**) |
| `{{RG_SE_HOUVER}}` | ", portador do RG n. ..." | ", portadora do RG n. ..." |

A profissão também se flexiona quando houver forma feminina consagrada
(motorista é comum de dois gêneros; agricultor/agricultora, professor/
professora, etc.).

Os demais placeholders variam por template — abra o `.docx` correspondente (ou
rode `pandoc -t markdown` nele) para ver a lista exata antes de montar o
JSON. No CH, o campo de nome é `{{NOME_CONTRATANTE}}`; no completo, o objeto
é `{{DESCRICAO_DO_OBJETO}}` (pode ter várias linhas) e há também
`{{VALOR_E_CONDICOES_DE_PAGAMENTO}}`.

Se `{{RG_SE_HOUVER}}` não se aplicar, substitua por string vazia `""`.

## Passo 4 — Confira antes de entregar

Sempre renderize e olhe o resultado antes de enviar ao usuário — é fácil
esquecer um placeholder:

```bash
python scripts/office/soffice.py --headless --convert-to pdf saida/procuracao_<cliente>.docx
pdftoppm -jpeg -r 100 saida/procuracao_<cliente>.pdf pagina
```

(o caminho de `soffice.py` é o da skill `docx`, ex.:
`/root/.claude/skills/docx/scripts/office/soffice.py` neste ambiente — ajuste
se necessário). Leia a imagem gerada e confirme que:

- o timbre (cabeçalho e rodapé) aparece normalmente;
- não sobrou nenhum `{{...}}` no texto — se sobrar, é sinal de um dado que
  faltou perguntar ao usuário;
- os dados do cliente e o objeto estão corretos.

Entregue o `.docx` final ao usuário (não o PDF de conferência, a menos que
ele peça um PDF).

## Por que isso importa

O timbre identifica formalmente o escritório perante clientes, cartórios e
tribunais — usar sempre o mesmo timbre em todos os documentos (a mesma
imagem do documento "Procuração NOVO" já usada em todos os arquivos reais do
escritório) mantém a identidade visual consistente e evita retrabalho de
formatação a cada novo caso.
