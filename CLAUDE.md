# Küster & Francisco Advocacia - Central de Automações

> Escritório: **Küster & Francisco Advocacia e Consultoria Jurídica** (CNPJ 38.949.535/0001-86),
> Ituporanga/SC. Sócio titular: **Dr. Álvaro Küster (OAB/SC 47.188)**.
> Nicho: **ação trabalhista de motorista profissional (caminhoneiro)** contra transportadoras.
> Equipe: Bernardo Andrade (tráfego pago e atendimento comercial), Dra. Bruna (revisão das iniciais),
> Ana (protocolos), a sócia (financeiro, meio período), Gabriel Duarte Hillesheim (CRM próprio / TI).
> Ferramentas do escritório: ADVBOX, Asaas, ZapSign, WhatsApp pela D-API, Meta Ads, Google Drive.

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

## Mapa: etapa do escritório -> módulo
| Etapa | Módulo | Comandos |
|---|---|---|
| Lead chega do anúncio, Bernardo liga | `COMERCIAL/` | `qualificar`, `transcrever`, `lead`, `painel`, `mensagem` |
| Fechou: contrato, procuração, pasta, cobrança de documentos | `CONTRATACAO/` | `novo`, `enviar`, `acompanhar`, `painel`, `exemplo` |
| Documentos completos: minuta da inicial para a Dra. Bruna | `JUDICIAL/` | `checklist`, `inicial` |
| Processo andando: intimações, prazos, avisos ao cliente | `CONTROLADORIA/` | `varredura`, `avisos-cliente`, `relatorio-clientes`, `planilha`, `parados`, `finalizar` |
| Honorários, inadimplência, fechamento | `FINANCEIRO/` | `cobranca`, `inadimplencia`, `fechamento`, `honorarios-novos` |
| **Produto quitação de financiamento imobiliário**: IA atende o lead no WhatsApp (47) 3533-5141, pré-qualifica e marca a reunião na agenda do e-mail do escritório, com a Fernanda Hammer (closer) convidada | `IMOBILIARIO/` | `pendencias`, `simular`, `horarios`, `servidor`, `webhook`, `painel`, `conversa`, `pausar`, `retomar` |
| **Produto gestante** (pediu demissão sem sindicato / dispensada grávida): IA atende, qualifica, manda a procuração + CH pelo Autentique, cobra os documentos e entrega em FAZER INICIAL | `GESTANTE/` | `pendencias`, `simular`, `modelo`, `servidor`, `webhook`, `painel`, `conversa`, `pausar`, `retomar`, `aprovar`, `protocolado` |

Uso: `python MODULO/main.py <comando>` na pasta do sistema. Quase todo comando aceita `--exemplo`
(dados fictícios, não toca em nada real).

## Estrutura
```
NUCLEO/          ambiente (.env, caminhos), ia (Claude), docx_kuster (timbrado), caminhos
INTEGRACOES/     advbox, asaas, zapsign, autentique, dapi_whatsapp, comunica_djen (DJEN/PJe), meta_ads, gmail, google_agenda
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
git clone https://github.com/pabadvogados-hub/kuster-francisco-advocacia.git
cd kuster-francisco-advocacia
deploy\instalar_windows.bat
copy config\.env.example config\.env     (e preencher)
python CONTRATACAO/main.py exemplo        (teste com caso fictício)
```

## O que NÃO fazer
- Não colocar chave de API, token ou senha em arquivo versionado: tudo no `config/.env`.
- Não apagar os `[PREENCHER]` dos modelos sem o texto oficial do escritório - eles são a trava.
- Não subir para este repositório nada com dado real de cliente (nome, CPF, documento, gravação).
  O repositório é **público**: serve para instalar o sistema em qualquer máquina do escritório.
