# O que falta para o sistema rodar com a cara do escritório

O ambiente foi montado em 21/10/2026 **antes do briefing**, com o que foi dito na reunião de
07/10/2026. Está tudo funcionando com dados fictícios. Esta é a lista do que destrava cada parte.
Não precisa responder tudo de uma vez: cada item liberado já destrava o seu pedaço.

---

## 1. O que trava o envio HOJE (prioridade)

| O que falta | Onde entra | O que destrava |
|---|---|---|
| **2 ou 3 iniciais trabalhistas suas** (as melhores, em .docx ou PDF) | viram `BASE_CONHECIMENTO/DNA_PECAS.md` | a minuta sai no seu estilo e com as suas teses; hoje sai marcada como ESTRUTURA PROVISÓRIA e sem jurisprudência |
| **Papel timbrado oficial** (.docx, ou uma peça protocolada para reconstruir) | `config/timbrado_modelo.docx` | documento sai no timbrado do escritório |
| **Modelo oficial de contrato, procuração e declaração** | `DOCS_MODELOS/` | hoje são provisórios com `[PREENCHER]`, e o `[PREENCHER]` trava o envio para assinatura |
| **Cláusula de honorários**: o % de êxito incide sobre o bruto da condenação ou sobre o líquido? E a sucumbência, fica com quem? | `config/escritorio.py` → `HONORARIOS` | contrato para de travar |
| **Custas e perícia**: quem paga quando não há gratuidade | cláusula 4ª do contrato | contrato para de travar |
| **Regra de rescisão** do contrato (cliente desiste ou faz acordo sozinho) | cláusula 5ª do contrato | contrato para de travar |

---

## 2. Dados do escritório que faltam

- Telefone comercial, site e Instagram (hoje `[CONFERIR]` no rodapé dos documentos).
- **Nome completo e OAB da sócia e da Dra. Bruna** - elas entram como outorgadas na procuração.
- Cor da marca do escritório (hoje está um azul sóbrio provisório).
- **Todas as inscrições de OAB que aparecem nas intimações** (inclusive de outros estados).
  Sem isso a varredura do DJEN perde publicação - foi o que aconteceu em outro escritório:
  40 de 58 intimações só apareciam por uma segunda OAB.

## 3. Acessos (cada um libera um módulo)

| Acesso | Onde | Libera |
|---|---|---|
| `ANTHROPIC_API_KEY` | console.anthropic.com | triagem, qualificação e minutas (**é o único indispensável**) |
| GrapeCRM (token em Integrações > N8N) | já contratado; `GRAPE_TOKEN` no `.env` | WhatsApp: documentos e cobrança automática (a D-API foi abandonada em 16/11/2026) |
| Token do ADVBOX | ADVBOX → Configurações → API | tarefas, prazos e cadastro do processo |
| Token do Asaas | Asaas → Integrações | cobrança de honorários |
| Token do ZapSign | ZapSign → API | contrato e procuração assinados pelo celular |
| Meta Ads (leitura) | Gerenciador de Negócios | custo por lead no painel |
| VPS, cerca de R$ 50/mês | opcional | rotinas rodando 24h sem depender da máquina ligada |

## 4. IDs do ADVBOX

Rodar `python INTEGRACOES/advbox_integration.py` com o token preenchido: ele lista os usuários e
os tipos de tarefa da conta. Preencher em `config/equipe.py`:

- ID de cada pessoa (Dr. Álvaro, sócia, Bernardo, Dra. Bruna, Ana).
- Nome exato dos tipos de tarefa que o escritório usa (hoje o sistema procura por
  `SOLICITAR DOCUMENTOS`, `ELABORAR PECA` e `PROTOCOLO`).
- Tipo de processo e fase inicial (`ADVBOX_TIPO_PROCESSO`, `ADVBOX_FASE_INICIAL` no `.env`).

Enquanto um ID estiver vazio, a tarefa daquele cargo **não é criada** - o sistema avisa em vez de
mandar para a pessoa errada.

## 5. Decisões do escritório que o sistema precisa saber

1. **Prazos internos** (hoje em `config/escritorio.py` → `PRAZOS`): cobrança de documentos em D+1,
   minuta pronta 5 dias depois dos documentos, protocolo 1 dia depois da revisão. Confirmar.
2. **Honorário prévio**: na reunião ficou "não cobra do caminhoneiro, só êxito". Está assim no
   sistema, com 30% - confirmar o percentual.
3. **Checklist de documentos** (`CHECKLIST_DOCUMENTOS`): confirmar o que é obrigatório para a sua
   inicial. Hoje: CNH, endereço, CTPS, holerites, prova de jornada, extratos, FGTS.
4. **Subpastas da pasta do cliente**: hoje são 13, numeradas. Se o escritório já tem um padrão no
   servidor, mandar que a gente usa o mesmo.
5. **Teses que o escritório não gosta de usar**: toda tese tem risco. Diga quais ficam de fora.

## 6. O que já está pronto e testado (21/10/2026)

- Qualificação do lead pela IA, a partir das mensagens do WhatsApp (`COMERCIAL/main.py qualificar --exemplo`).
- Transcrição da ligação (faster-whisper local, sem custo, ou API).
- Funil local com as etapas do Kanban combinado, inclusive o alerta das colunas que devem ficar vazias.
- Relatório de triagem completo a partir da transcrição: vínculo, jornada, verbas candidatas com a
  prova de cada uma, gatilhos (prescrição!), gaps e estratégia candidata.
- Contrato, procuração e declaração preenchidos com os dados do cliente, com trava de envio.
- Pasta do cliente criada e organizada, documento classificado na subpasta certa.
- Cobrança automática dos documentos que faltam, em 3 toques, pelo WhatsApp.
- Minuta de reclamação trabalhista a partir da triagem (testada: 157 linhas, 18 pontos marcados
  para a revisão, nenhuma jurisprudência inventada).
- Varredura do DJEN com prazos da Justiça do Trabalho (recurso ordinário 8 dias, embargos 5).
- Cobrança de honorários, inadimplência e fechamento pelo Asaas.
- Instalador para Windows e agendador das rotinas.
- **Google Drive integrado** (21/10/2026): as pastas dos clientes do sistema ficam em
  `G:\Meu Drive\KF - ESCRITÓRIO\3. TRABALHISTA\004. SISTEMA - MOTORISTAS` (conta
  drivekusterfrancisco@gmail.com, pelo Google Drive para computador). Em cada máquina nova:
  instalar o Drive para computador, entrar nessa conta e copiar a linha `PASTA_CLIENTES_RAIZ` do
  `config/.env.example` para o `config/.env`.

## 7. Produto novo: quitação de financiamento imobiliário (21/10/2026)

A IA atende o lead no WhatsApp do produto, **(47) 3533-5141**. Ela pré-qualifica nas quatro teses
(seguro habitacional MIP, revisional, FGTS/quitação antecipada, FCVS/SFH) e marca a reunião online
pelo Google Meet na **agenda do e-mail do escritório (advkusterfrancisco@gmail.com)**, com a
**Fernanda Hammer** (closer) convidada no evento. Urgência (leilão, despejo)
e pedido de falar com uma pessoa vão direto para a Fernanda. Se ela responder pelo celular do
produto, a IA para de responder aquele lead.

`python IMOBILIARIO/main.py pendencias` mostra o que ainda trava. Hoje falta:

| O que falta | Quem | Onde |
|---|---|---|
| Número (47) 3533-5141 conectado no GrapeCRM (conexão "fixo") | escritório | `config/whatsapp.py` |
| E-mail Google da Fernanda (e o WhatsApp pessoal dela, para o aviso no celular) | Fernanda | `config/imobiliario.py` → `CLOSER` |
| Horários em que ela atende e duração da reunião (hoje: seg a sex, 9h-12h e 14h-18h, 30 min) | Fernanda | `config/imobiliario.py` → `REUNIAO`, depois `confirmado: True` |
| A primeira reunião é gratuita? | Dr. Álvaro | `REUNIAO['gratuita']` |
| Autorizar o Google Agenda **com a conta do escritório, advkusterfrancisco@gmail.com** (`python INTEGRACOES/google_agenda.py autorizar`). Usa o mesmo cliente OAuth do Gmail, copiado como `config/credentials_agenda.json` | Dr. Álvaro + TI | máquina do servidor |
| **Servidor ligado 24h com endereço público HTTPS** (a VPS do item 3, ou um túnel da Cloudflare). Sem ele o GrapeCRM não tem para onde mandar as mensagens | Dr. Álvaro ou Bernardo | `servidor --enviar` + `webhook https://...` |
| Revisar as perguntas de cada tese (`TESES`) e as situações urgentes (`URGENCIAS`) | Dr. Álvaro | `config/imobiliario.py` |

Ordem para ligar:
1. `simular --exemplo` e `simular` (com a chave da Anthropic): ver como a IA conversa e ajustar o tom.
2. `servidor` **sem** `--enviar` (modo sombra): recebe lead de verdade, mas a resposta fica só em
   `SAIDA/imobiliario/sombra.log`. Nessa fase a Fernanda atende manualmente e compara.
3. `servidor --enviar`: atendimento automático. Acompanhar por `painel` e `conversa <telefone>`.

## 8. Produto novo: gestante (21/10/2026)

A IA atende a lead do anúncio no WhatsApp do produto, qualifica (pediu demissão sem o sindicato,
foi dispensada grávida, fim de experiência grávida), apresenta a condição de honorários aprovada,
coleta os dados, manda o link do **Autentique** (procuração + CH no mesmo documento, como nos
caminhoneiros), confirma a assinatura, cria a pasta da cliente no Drive e cobra os documentos.
Com os obrigatórios na pasta, a lead vai para **FAZER INICIAL** e a Ana recebe o aviso (POP 3).
O ADVBOX continua só depois do protocolo: `GESTANTE/main.py protocolado <tel> <número> --enviar`.
O fluxo inteiro está desenhado em `docs/GESTANTE.md` e no Drive (19. DIGITAL > 004 - Campanha gestantes).

`python GESTANTE/main.py pendencias` mostra o que ainda trava. Hoje falta:

| O que falta | Quem | Onde |
|---|---|---|
| Número do WhatsApp do produto, conectado no GrapeCRM | Dr. Álvaro | `PRODUTO["whatsapp"]` e `config/whatsapp.py` |
| % de honorários de êxito (caminhoneiros: 30% sobre o bruto) | Dr. Álvaro | `config/gestante.py` → `HONORARIOS` |
| Confirmar a Dra. Bruna como outorgada do produto | Dr. Álvaro | `ADVOGADA` |
| Aprovar os textos que a IA usa para explicar a lei | Dr. Álvaro / Dra. Bruna | `EXPLICACAO` |
| "Se não houver caso, não cobra nada"? | Dr. Álvaro | `FECHAMENTO["sem_caso_sem_custo"]` |
| Token do Autentique, pasta "PROC - GESTANTES" criada e webhook cadastrado | escritório | `AUTENTIQUE_*` no `.env` |
| Origem "DIG TRAB - GESTANTE" criada no ADVBOX | Ana | ADVBOX → Configurações |
| Endpoint do CRM para mover o card sozinho (contrato em `GESTANTE/crm.py`) | Dr. Álvaro ou Bernardo | `CRM_WEBHOOK_URL` |
| Servidor 24h com HTTPS (o mesmo do imobiliário serve, porta 8081) | Dr. Álvaro ou Bernardo | `servidor --enviar` + `webhook https://...` |

Ordem para ligar: `simular --exemplo --honorarios 30` → `servidor` (sombra) → `servidor --enviar`.

## 9. Combinado da reunião de 07/10 que ainda não virou código

- **Resumo diário do ADVBOX** para a sócia (tarefas do dia, contas a pagar e a receber) - bônus
  prometido. Falta o token do ADVBOX para montar.
- **Auditoria do financeiro** (a conversa falou em desvio de R$ 3 a 5 mil): depende do acesso ao
  Asaas e ao extrato.
- **Integração do funil local com o CRM (GrapeCRM)**: hoje o funil é um arquivo local com as mesmas
  etapas, de propósito - se for preciso, é só importar.
