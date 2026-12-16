# Küster & Francisco Advocacia - Central de Automações

> Escritório: **Küster & Francisco Advocacia e Consultoria Jurídica** (CNPJ 38.949.535/0001-86),
> Ituporanga/SC. Sócio titular: **Dr. Álvaro Küster (OAB/SC 47.188)**.
> Nicho: **ação trabalhista de motorista profissional (caminhoneiro)** contra transportadoras.
> Equipe (24/11/2026): sócios Dr. Álvaro (diretor dos produtos digitais) e Dra. Rita Aquino (financeiro;
> imobiliário/sucessório). Digital caminhoneiro: Dra. Bruna Busarello (responsável técnica do operacional),
> Ana Ketlen (assistente da Bruna), Dra. Ana Karolina (vendedora, remota), Bernardo de Andrade (tráfego e CRM).
> Fernanda Hammer (assistente do Dr. Álvaro), Gabrielli (secretaria). (Gabriel Duarte Hillesheim não é da K&F: só sócio do Dr. Álvaro na AGB.)
> A Dra. Ana Karolina usa só o GrapeCRM e uma pasta do Drive compartilhada: sem ADVBOX, sem este sistema.
> Parceiras não celetistas: Fernanda Rúbia, Bianka Meurer, Daniela França, Tânia Pretti, Kelly Hilleshein.
> Ferramentas do escritório: ADVBOX, Asaas, ZapSign, GrapeCRM (funil + WhatsApp), Meta Ads, Google Drive.
> **WhatsApp só pelo GrapeCRM** (decisão do Dr. Álvaro, 16/11/2026): a D-API foi abandonada.
> Todo envio passa por `INTEGRACOES/whatsapp.py`; o número de cada parte está em `config/whatsapp.py`.

## Estado do projeto
Ambiente montado em **21/10/2026**, **antes do briefing**. Tudo que depende de informação do
escritório está marcado com `[CONFERIR]` ou `[PREENCHER]` e **trava o envio** de propósito.
O que falta para destravar está em **`docs/ONBOARDING.md`** - é a lista curta que substitui o briefing.

## Regra de ouro
- **A IA não protocola e não envia nada ao cliente nem ao processo sem flag explícita.**
  Toda peça, mensagem e relatório sai para revisão humana.
- Nunca inventar dado de cliente, empresa, jornada, valor, data ou jurisprudência.
  Sem dado: `[CONFERIR]`.
- Documento com `[CONFERIR]` ou `[PREENCHER]` **nunca** vai para assinatura (trava no código).
- Nada sai do escritório sem a flag (`--enviar`, `--criar-tarefas`) **e** a credencial no `config/.env`.
- Regra do Dr. Álvaro (reunião 07/10/2026): **as colunas de revisão e de inicial ficam vazias**.
  Conferência diária pela manhã, em vez de prazo longo parado no CRM.
- Só vai para o ADVBOX **depois que existe número de processo**. Antes disso o caso vive no funil.
- **Exceção única (autorizada pelo Dr. Álvaro em 21/10/2026):** a IA de atendimento do produto
  imobiliário (`IMOBILIARIO/`) conversa com o lead e marca a reunião com a Fernanda sozinha.
  Ela continua proibida de prometer resultado, estimar valor, falar de honorários ou dar parecer.
  Só atende de verdade com `servidor --enviar` e com `pendencias` zeradas. Sem a flag, roda em modo sombra.
- **Segunda exceção (pedida pelo Dr. Álvaro em 21/10/2026):** a IA do produto gestante (`GESTANTE/`)
  qualifica, manda o link da procuração + CH pelo Autentique e cobra os documentos sozinha.
  Percentual de honorários, link e listas saem do código, nunca da IA; ela não promete resultado,
  não estima valor e não negocia. Perfil fora da regra (justa causa, temporária, prazo de 2 anos
  perto de vencer, acordo, sem carteira) vai para a equipe. Mesmas travas: `servidor --enviar` +
  `pendencias` zeradas; a inicial continua revisada pela Dra. Bruna.
- **Terceira exceção (autorizada pelo Dr. Álvaro em 16/11/2026):** no caminhoneiro, a IA faz o
  **pré-atendimento** (`COMERCIAL/pre_atendimento.py`): primeiro contato (inclusive para quem preencheu
  o formulário e não chamou) e as perguntas de filtro do POP 002, pelo WhatsApp do Grape, como
  assistente virtual. O card fica em LIGAR; terminou, vai atribuído à vendedora com o resumo.
  A IA para se a equipe responder. **Horário (23/11/2026):** seg a sex só com lead que chegou das 20h às 7h59
  (para às 8h e passa a conversa à vendedora); sábado, domingo e feriado o dia todo.
  **Fechamento (autorizado em 23/11/2026):** no perfil (inclusive sem registro, MEI/agregado, justa causa,
  24-25 meses e quem ainda está na empresa; já tem processo -> equipe), apresenta os honorários com texto fixo
  (30% do êxito, só paga se receber), colhe os dados, confere com o cliente e manda a procuração + CH pelo
  Autentique (`COMERCIAL/contrato_caminhoneiro.py`, timbrado oficial). Avisa que o escritório liga para os
  detalhes. Desconto -> "passo ao responsável" e a vendedora assume (reporta à Dra. Bruna ou ao Dr. Álvaro).
  Assinou -> AG DOCS. Nunca negocia nem estima valor. Trava: `FECHAMENTO['confirmado']` em `config/pre_atendimento.py`.
- **Quarta exceção (autorizada pelo Dr. Álvaro em 16/11/2026):** o **follow-up do POP 004** sai
  sozinho (`COMERCIAL/followup.py`), com os textos do banco 004.1 copiados em `config/followup.py`
  (aprovados por ele para envio automático). Respondeu -> para tudo -> LIGAR. A reativação
  (`COMERCIAL/reativacao.py`) monta o plano pela IA; o plano ainda espera `aprovar` da vendedora.

## Quem está usando esta máquina (pedido do Dr. Álvaro, 16/12/2026)
- O sistema roda em várias máquinas. **Comando dado por uma pessoa sai no nome dela, nunca no do Dr. Álvaro
  por padrão.** O dono da máquina está em `config/.env` -> `ADVBOX_USER_RESPONSAVEL` (ID ou nome);
  `config.equipe.remetente_maquina()` devolve o ID dele.
- Tarefa no ADVBOX pedida na conversa: `from` = `remetente_maquina()`.
- **Máquina sem dono configurado** (`ADVBOX_USER_RESPONSAVEL` vazio no `config/.env`; a do Dr. Álvaro já
  está com 148502): na primeira conversa, antes de criar qualquer coisa, **perguntar o nome de quem está
  usando**, rodar `python deploy/configurar_usuario.py --pessoa "<nome>"` e conferir com `--checar`.
  Nunca assumir o Dr. Álvaro. Se a pessoa não tiver usuário no ADVBOX, avisar e não criar tarefa.
  Rascunho, assinatura de mensagem e peça: no nome de quem pediu (peça trabalhista continua só da Dra. Bruna).
- Exceção: as rotinas automáticas que o próprio Dr. Álvaro definiu com remetente dele (depósitos, e-mails de
  caso, vigia, inadimplência) continuam no nome dele.
- **Conta do Claude: a do Dr. Álvaro em todas as máquinas, de propósito** (16/12/2026). Fernanda Hammer,
  Dra. Rita, Dra. Bruna, Ana Ketlen e Bernardo trabalham como extensão dele, cada um na sua função: não pedir para
  trocar de conta. Por isso a conta logada (e o e-mail dela) **não diz quem está digitando**: quem diz é o
  `ADVBOX_USER_RESPONSAVEL` da máquina. Gmail/Agenda/Drive saem pela conta dele, e isso está certo.

## Quem pode alterar o sistema (Dr. Álvaro, 16/12/2026)
- **Só o Dr. Álvaro (148502) e o Bernardo (152289)** - `config.equipe.pode_alterar_sistema()`.
- Nas demais máquinas (Fernanda Hammer, Dra. Rita, Dra. Bruna, Ana Ketlen; máquina sem dono = também), o
  Claude faz o trabalho do dia a dia (peças, análises, tarefas no ADVBOX, rascunhos, leitura) e **NÃO**:
  altera código ou configuração deste repositório, faz commit/push, mexe na VPS (SSH, Hostinger, systemd),
  cria/altera rotina agendada (Agendador do Windows, cron, `/schedule`, `/loop`) nem liga/desliga automação
  do Grape. Atualizar a máquina (`git pull`) e rodar `configurar_usuario.py` pode.
- Se pedirem algo assim: explicar que precisa da aprovação do Dr. Álvaro e registrar o pedido com
  `python deploy/pedir_alteracao.py "<o que a pessoa quer>"` -> tarefa para ele no processo interno do
  ADVBOX (card 7690463), em nome de quem pediu. Não fazer "só um teste" nem deixar pronto sem enviar.
  A tarefa já traz a frase de aprovação. Quando o Dr. Álvaro mandar "Aprovo o pedido de alteração de
  <nome> de <data>: ...", fazer a alteração (na máquina dele) e, ao terminar, dizer a ele o que avisar à pessoa.
- Trava no Git: `deploy/hooks/pre-push` recusa o envio de quem não pode. Nunca contornar (`--no-verify`).

## Mapa: etapa do escritório -> módulo
| Etapa | Módulo | Comandos |
|---|---|---|
| Lead chega do anúncio, Bernardo liga | `COMERCIAL/` | `qualificar`, `transcrever`, `lead`, `painel`, `mensagem` |
| Fechou: contrato, procuração, pasta, cobrança de documentos | `CONTRATACAO/` | `novo`, `enviar`, `acompanhar`, `painel`, `exemplo` |
| Documentos completos: minuta da inicial para a Dra. Bruna | `JUDICIAL/` | `checklist`, `inicial` |
| Processo andando: intimações, prazos, avisos ao cliente | `CONTROLADORIA/` | `varredura`, `avisos-cliente`, `relatorio-clientes`, `planilha`, `parados`, `finalizar` |
| Honorários, inadimplência, fechamento | `FINANCEIRO/` | `cobranca`, `inadimplencia`, `fechamento`, `honorarios-novos` |
| Alvará na conta da KF: recibo do acerto (pasta do Drive), checagem de débito/cessão, tarefa "RECIBO PRONTO, CONFERIR e chamar o cliente"; recibo assinado (físico ou digital) -> Rita lança + card encerrado | `FINANCEIRO/recibo.py` | `recibo gerar`, `recibo acompanhar`, `recibo lista` |
| Gestão diária: leads, campanhas Meta, contratos, controladoria despachada, tarefas atrasadas (só leitura, HTML em `SAIDA/gestao/`) | `GESTAO/` | `painel` |
| **Produto quitação de financiamento imobiliário**: IA atende o lead no WhatsApp (47) 3533-5141, pré-qualifica e marca a reunião na agenda do e-mail do escritório, com a Fernanda Hammer (closer) convidada | `IMOBILIARIO/` | `pendencias`, `simular`, `horarios`, `servidor`, `webhook`, `painel`, `conversa`, `pausar`, `retomar` |
| **Produto gestante** (pediu demissão sem sindicato / dispensada grávida): IA atende, qualifica, manda a procuração + CH pelo Autentique, cobra os documentos e entrega em FAZER INICIAL | `GESTANTE/` | `pendencias`, `simular`, `modelo`, `servidor`, `webhook`, `painel`, `conversa`, `pausar`, `retomar`, `aprovar`, `protocolado` |

Uso: `python MODULO/main.py <comando>` na pasta do sistema. Quase todo comando aceita `--exemplo`
(dados fictícios, não toca em nada real).

## Estrutura
```
NUCLEO/          ambiente (.env, caminhos), ia (Claude), docx_kuster (timbrado), caminhos
INTEGRACOES/     advbox, asaas, zapsign, autentique, grape (CRM), whatsapp (via Grape), comunica_djen (DJEN/PJe), meta_ads, gmail, google_agenda
COMERCIAL/       qualificação do lead, transcrição da ligação, funil local
CONTRATACAO/     triagem pela IA, documentos, pasta do cliente, envio, acompanhamento
JUDICIAL/        checklist de prova e minuta da inicial
CONTROLADORIA/   varredura do DJEN, prazos, tarefas no ADVBOX, avisos e relatório ao cliente
FINANCEIRO/      cobrança (Asaas + WhatsApp), inadimplência, fechamento
IMOBILIARIO/     produto quitação de financiamento: IA de atendimento, agenda da closer, webhook
GESTANTE/        produto gestante: IA de atendimento e fechamento, Autentique, pasta no Drive, cobrança de docs
BASE_CONHECIMENTO/  DNA_PECAS.md (VAZIO: esperando as peças-modelo do escritório)
DOCS_MODELOS/    contrato, procuração, declaração (PROVISÓRIOS - travam o envio)
config/          escritorio.py, equipe.py, imobiliario.py (regras do produto), .env (não versionado)
deploy/          instalador Windows, agendador de rotinas, gerador dos modelos provisórios
SAIDA/           relatórios gerados (não versionado: tem dado de cliente)
CLIENTES/        pastas dos clientes (não versionado)
```

## Primeiros passos na máquina do escritório
```
git clone https://github.com/advkuster-collab/kuster-francisco-equipe.git
cd kuster-francisco-equipe
deploy\instalar_windows.bat
copy config\.env.example config\.env     (e preencher)
python CONTRATACAO/main.py exemplo        (teste com caso fictício)
```

## O que NÃO fazer
- Não colocar chave de API, token ou senha em arquivo versionado: tudo no `config/.env`.
- Não apagar os `[PREENCHER]` dos modelos sem o texto oficial do escritório - eles são a trava.
- Não subir para este repositório nada com dado real de cliente (nome, CPF, documento, gravação).
  O repositório é **público**: serve para instalar o sistema em qualquer máquina do escritório.
