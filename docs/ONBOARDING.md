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
| D-API (sessão + token) | contratar, cerca de R$ 90/mês | WhatsApp: documentos e cobrança automática |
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

## 7. Combinado da reunião de 07/10 que ainda não virou código

- **Resumo diário do ADVBOX** para a sócia (tarefas do dia, contas a pagar e a receber) - bônus
  prometido. Falta o token do ADVBOX para montar.
- **Auditoria do financeiro** (a conversa falou em desvio de R$ 3 a 5 mil): depende do acesso ao
  Asaas e ao extrato.
- **Integração com o CRM do Gabriel**: hoje o funil é um arquivo local com as mesmas etapas, de
  propósito - quando o CRM estiver no ar, é só importar.
