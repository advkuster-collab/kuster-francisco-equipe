---
name: formatacao-pecas
description: Padrão Operacional (POP) de formatação de peças processuais e de jurisprudência da Küster & Francisco Advocacia, para ser aplicado sempre que Alvaro pedir para "redigir/elaborar/montar uma petição", "fazer uma contestação/réplica/recurso/manifestação", "transcrever uma jurisprudência/julgado/ementa" ou qualquer peça judicial em .docx. Use SEMPRE o modelo `assets/modelo_peticao_base.docx` (já com o timbre oficial do escritório embutido no cabeçalho e rodapé) como ponto de partida padrão para qualquer petição nova — NUNCA gere uma peça do zero sem timbre nem em fonte diferente de Verdana. Consulte esta skill mesmo que o usuário não mencione formatação explicitamente, pois as regras de fonte, espaçamento, recuo e citação de jurisprudência devem ser aplicadas por padrão em toda peça do escritório.
---

# Formatação de Peças — Küster & Francisco

Esta skill registra o Procedimento Operacional Padrão (POP) do escritório
para a formatação de peças processuais e de transcrições de jurisprudência.
Ele deve ser seguido em qualquer petição, contestação, réplica, recurso,
manifestação ou peça judicial semelhante produzida para o escritório — a
formatação é um padrão de identidade do escritório, não uma preferência
pontual do caso.

## Modelo padrão a usar

Sempre que for gerar uma peça em `.docx`, comece a partir de
`assets/modelo_peticao_base.docx`. Esse arquivo já traz:

- o timbre oficial do escritório (cabeçalho com a marca Küster & Francisco e
  os sócios, rodapé com telefone, e-mail e endereço) — o mesmo timbre usado
  nos documentos reais do escritório (ver também a skill
  `procuracao-contrato-honorarios`, que usa o mesmo cabeçalho/rodapé);
- os estilos de parágrafo já configurados de acordo com o POP abaixo
  (`Normal`, `TituloPeca`, `TopicoPeca`, `Jurisprudencia`);
- um esqueleto completo de petição inicial (endereçamento, número do
  processo, qualificação, título, DOS FATOS, DO DIREITO — com exemplo de
  jurisprudência recente e antiga —, DOS PEDIDOS, valor da causa e fecho)
  para servir de referência de estrutura e ser adaptado a cada caso.

Nunca edite ou substitua o cabeçalho/rodapé do template — toda edição deve
ocorrer no corpo do texto. Ao montar uma peça nova, copie o template,
preencha os campos entre `{{...}}` com os dados reais do caso (nunca invente
dados), apague os blocos que não se aplicam (ex.: "Processo n." não existe
em petição inicial) e adicione/remova tópicos conforme a peça exigir.

Depois de preencher, renderize e confira visualmente antes de entregar (ver
a skill `docx`, seção "Verify the output" — `soffice.py --convert-to pdf` +
`pdftoppm`), conferindo que: o timbre aparece normalmente; não sobrou
nenhum `{{...}}`; a fonte, o recuo e os espaçamentos abaixo foram
respeitados.

## POP — Petições

- **Fonte:** Verdana, tamanho 11, com recuo de primeira linha na marca "2"
  da régua do Word (aplicado por padrão em `assets/modelo_peticao_base.docx`
  como recuo de 2 cm — é a leitura padrão de mercado para "recuo da margem
  no número 2"; confirme com o usuário caso o escritório use uma medida
  diferente).
- **Espaçamento entre linhas:** simples, com espaçamento "antes" e "depois"
  do parágrafo igual a 0.
- **Espaço entre títulos:** no máximo 1 linha em branco entre um título e
  outro, com exceção do nome da peça (título principal), que pode ter até 2
  linhas em branco antes e depois.
- **Endereçamento:** sempre em **negrito** e **CAIXA ALTA**, **sem recuo**
  (começa na margem esquerda, sem o recuo de primeira linha do corpo), e
  sempre endereçado à **Vara** (ao Juízo), **nunca à pessoa do Juiz(a)** —
  inclusive nas peças criminais. Nunca usar "Excelentíssimo(a) Senhor(a)
  Doutor(a) Juiz(a)". Exemplos: "COLENDA 1ª VARA CÍVEL DA COMARCA DE
  [COMARCA]/[UF]", "COLENDA 2ª VARA CRIMINAL DA COMARCA DE [COMARCA]/[UF]",
  "COLENDA 1ª VARA DA COMARCA DE TROMBUDO CENTRAL/SC" (use a denominação
  da vara como consta no processo; ver o parágrafo inicial de
  `assets/modelo_peticao_base.docx`).
- **Número do processo:** linha "Processo n. [número]" **sem recuo** (na
  margem esquerda, como o endereçamento) e **sem negrito**.
- **Parágrafo logo após o título da peça** (ex.: "Em relação à peça
  apresentada por...", "Em face de..."): começa sempre com **letra
  maiúscula**, mesmo quando continua a frase da qualificação.
- **Endereçamento, número do processo e qualificação:** manter sempre o
  mesmo número de linhas em branco entre o endereçamento e o número do
  processo, e entre o número do processo e a qualificação — a consistência
  do espaçamento entre esses três blocos é a regra, não um valor fixo
  específico.
- **Título principal (nome da peça):** sempre centralizado, em **negrito** e
  com **sombreamento cinza (contraste 25%)** aplicado ao parágrafo inteiro
  (equivalente a "Branco, Plano de Fundo 1, Mais Escuro 25%" no seletor de
  sombreamento do Word — hex `BFBFBF`; já configurado no estilo `TituloPeca`
  do template).
- **Títulos dos tópicos** (ex.: "DOS FATOS", "DO DIREITO", "DOS PEDIDOS"):
  sempre no mesmo recuo de margem "2" do corpo do texto, com alinhamento
  justificado, em **negrito** e com o mesmo **sombreamento cinza (contraste
  25% / `BFBFBF`)** do título principal (já configurado no estilo
  `TopicoPeca` do template).
- **Nome das partes:** sempre em **negrito e caixa alta**, em toda a peça —
  na qualificação inicial, no "em face de", e em qualquer outra menção ao
  nome da parte ao longo do texto (DOS FATOS, DO DIREITO, DOS PEDIDOS
  etc.). No template, os campos `{{NOME_DA_PARTE EM CAIXA ALTA}}` e
  `{{PARTE_CONTRARIA EM CAIXA ALTA}}` já estão formatados em negrito — ao
  preencher, digite o nome real da parte em caixa alta mantendo o negrito.
- **DOS PEDIDOS:** cada alínea (a, b, c...) deve ficar em **parágrafo
  próprio** — nunca todas corridas em um único parágrafo —, cada uma
  **justificada** e com o **mesmo recuo de primeira linha** (marca "2" /
  2 cm) dos demais parágrafos do corpo do texto. O template já demonstra
  essa estrutura (parágrafo introdutório "Diante do exposto, requer-se a
  Vossa Excelência:" seguido de um parágrafo por alínea).

## POP — Jurisprudências

- **Fonte:** Verdana, tamanho 10, sempre em itálico, com recuo de margem na
  marca "4" da régua do Word (aplicado no template como recuo de 4 cm do
  bloco inteiro em relação à margem esquerda, seguindo a mesma lógica do
  recuo "2" acima).
- **Sem aspas** no início nem no final da transcrição.
- **Espaçamento entre linhas:** simples.
- **Grifo:** quando algum trecho da jurisprudência for grifado ou sublinhado
  para destaque, acrescentar ao final da transcrição o termo "(Grifou-se)".
- **Referência do julgado:**
  - jurisprudência **recente** → colocar a referência ao final da própria
    transcrição, em **negrito**;
  - jurisprudência **antiga** → colocar a referência em **nota de rodapé**,
    em vez de no corpo do texto.

O template já demonstra os dois casos (um exemplo de jurisprudência recente
com referência em negrito ao final, e um exemplo de jurisprudência antiga
com a referência em nota de rodapé) — use-os como modelo de formatação ao
inserir uma transcrição real.

## Observação sobre a medida dos recuos

O POP original do escritório descreve os recuos como "número 2" e "número
4" na régua do Word, sem especificar a unidade. O template foi construído
assumindo que a régua está configurada em centímetros (padrão do Word em
pt-BR) — ou seja, recuo de 2 cm para o corpo e títulos de tópico, e 4 cm
para jurisprudência, que também é a convenção mais comum em peças
jurídicas brasileiras para citações longas. Se o escritório usa outra
unidade ou outro valor exato, ajuste os estilos `Normal`, `TopicoPeca` e
`Jurisprudencia` em `word/styles.xml` do template (campos `w:ind`) e avise
para que esta skill seja corrigida.
