# Implantação do produto gestante - roteiro do Bernardo

Ordem de ligar: **instalar → preencher → testar → modo sombra → atendimento automático**.
Cada etapa só começa quando a anterior estiver OK. Quando travar, peça ao Claude no VS Code:
*"rode `python GESTANTE/main.py pendencias` e me explique o que falta"*.

Material de apoio: fluxo completo em `docs/GESTANTE.md`; tese, copys e POP no Drive em
`19. DIGITAL > 004 - Campanha gestantes`.

> **Regra:** senha, token e chave vão **só** no `config/.env`. Nunca em outro arquivo, nunca no
> GitHub (o repositório é público) e nunca em mensagem de grupo.

---

## Etapa 1 - Instalar na máquina (Bernardo, 30 min)

1. Instalar o **Python 3.12** (python.org, marcar "Add Python to PATH"), o **Git** e o **LibreOffice**
   (gera o PDF da procuração).
2. Instalar o **Google Drive para computador** e entrar na conta **drivekusterfrancisco@gmail.com**.
   Conferir que aparece `G:\Meu Drive\KF - ESCRITÓRIO\19. DIGITAL\004 - Campanha gestantes\002 - Clientes`.
3. No terminal do VS Code:
   ```
   git clone https://github.com/advkuster-collab/kuster-francisco-equipe.git
   cd kuster-francisco-equipe
   deploy\instalar_windows.bat
   ```
   O instalador já cria o `config\.env` a partir do modelo.
4. Teste sem nada real: `python GESTANTE/main.py simular --exemplo --honorarios 30`

## Etapa 2 - Pegar as respostas do Dr. Álvaro

Sem isso o sistema não envia nada (é trava de propósito). Levar a lista e anotar:

| Pergunta | Onde entra |
|---|---|
| Qual o **número do WhatsApp** do produto? (precisa ser WhatsApp Business, chip só para isso) | `config/gestante.py` → `PRODUTO["whatsapp"]` |
| Qual o **% de honorários de êxito**? (caminhoneiros: 30% sobre o bruto) | `HONORARIOS` → `percentual_exito` e `"confirmado": True` |
| A **Dra. Bruna** é a advogada que assina a procuração? | `ADVOGADA` → `"confirmado": True` |
| Aprova os **textos que a IA usa para explicar a lei**? (mostrar `EXPLICACAO`, ideal a Dra. Bruna ler junto) | `EXPLICACAO` → `"confirmado": True` |
| "Se não houver caso, não cobra nada" pode ser dito? | `FECHAMENTO["sem_caso_sem_custo"]` (True/False) |
| Quem recebe aviso no celular quando a lead assina e quando completa os documentos? | `AVISOS` → `equipe_whatsapp` |
| Na primeira semana, quer **aprovar cada procuração** antes de sair? (recomendado) | `FECHAMENTO["aprovar_contrato_antes_de_enviar"] = True` |

Depois de preencher, mostrar o texto da procuração + CH ao Dr. Álvaro: `python GESTANTE/main.py modelo`.

## Etapa 3 - Contas e chaves (Bernardo, com acesso do Dr. Álvaro)

Tudo vai no `config\.env`. O modelo de cada linha está no `config\.env.example`.

| O que | Onde conseguir | Linha do `.env` |
|---|---|---|
| Chave da Anthropic (a IA) | console.anthropic.com → API Keys | `ANTHROPIC_API_KEY` |
| Número do produto conectado no GrapeCRM | painel do Grape: Conexões > nova conexão, ler o QR Code com o celular do produto | `config/whatsapp.py` -> `CONEXOES["GESTANTE"]` |
| Token do Autentique | painel.autentique.com.br/perfil/api | `AUTENTIQUE_TOKEN` (deixar `AUTENTIQUE_SANDBOX=1` nos testes) |
| Pasta "PROC - GESTANTES" no Autentique | criar no painel; depois `python INTEGRACOES/autentique.py pastas` mostra o id | `AUTENTIQUE_PASTA_GESTANTE` |
| Pasta das clientes no Drive | caminho do item 2 da Etapa 1 | `PASTA_GESTANTE_RAIZ` |
| Segredo do webhook | pedir ao Claude: "gere um texto aleatório de 32 caracteres" | `GESTANTE_WEBHOOK_SEGREDO` |

Conferir: `python GESTANTE/main.py pendencias` - a lista de **travas** deve ficar só com o que
depende das Etapas 4 e 5.

## Etapa 4 - Pedir para a equipe

- **Ana:** criar a origem **"DIG TRAB - GESTANTE"** no ADVBOX (Configurações). Só é usada depois
  do protocolo.
- **Dr. Álvaro ou Bernardo:**
  1. **Servidor ligado 24h com endereço HTTPS** (o mesmo do imobiliário serve; o gestante usa a
     porta **8081**). Sem isso o GrapeCRM não tem para onde mandar as mensagens.
  2. Copiar o `config\.env` preenchido para o servidor (por meio seguro, nunca pelo GitHub).
  3. Opcional: endpoint do CRM para mover o card sozinho (formato em `GESTANTE/crm.py`) →
     `CRM_WEBHOOK_URL` e `CRM_WEBHOOK_SEGREDO`. Sem isso o card é movido a mão pelo `painel`.

## Etapa 5 - Ligar em modo sombra (3 a 5 dias)

No servidor:
```
python GESTANTE/main.py servidor
python GESTANTE/main.py webhook https://ENDERECO-DO-SERVIDOR
```
- O comando `webhook` mostra como cadastrar o endereço no painel do GrapeCRM e **mostra a URL do Autentique**: cadastrar essa
  URL no painel do Autentique (Desenvolvedor → Webhooks) e copiar o segredo para
  `AUTENTIQUE_WEBHOOK_SEGREDO`.
- Em modo sombra a IA **lê** as leads de verdade, mas a resposta fica só no log
  (`SAIDA/gestante/`). O atendimento é feito **à mão** pelo celular do produto.
- Todo dia: comparar o que a IA teria respondido com o que foi respondido. Ver com
  `python GESTANTE/main.py painel` e `python GESTANTE/main.py conversa <telefone>`.
  Ajustes de tom e de perguntas: pedir ao Claude e mostrar ao Dr. Álvaro.
- Fazer **uma assinatura de teste** com o próprio celular (sandbox ligado) e conferir que a pasta
  apareceu no Drive com a procuração.

## Etapa 6 - Atendimento automático

Só com o **ok do Dr. Álvaro** depois do modo sombra:
1. `AUTENTIQUE_SANDBOX=0` no `.env` (a partir daqui o documento vale e consome crédito).
2. `python GESTANTE/main.py pendencias` → **nenhuma trava**.
3. `python GESTANTE/main.py servidor --enviar`
4. Subir os anúncios. Cada anúncio com a **mensagem pronta** dele no botão do WhatsApp
   (copys no Drive).

## Rotina depois de ligado

| Quando | O quê | Comando |
|---|---|---|
| Toda manhã | ver as leads e mover os cards no CRM | `painel` |
| Lead foi para a equipe (justa causa, temporária, prazo perto etc.) | ligar para ela | `painel` mostra quem |
| Quiser assumir uma conversa | só responder pelo celular do produto: a IA para sozinha | `retomar <tel>` devolve para a IA |
| Pausar a IA para uma lead | | `pausar <tel>` |
| Procuração esperando aprovação (se ligado) | conferir e liberar | `aprovar <tel>` |
| Ana protocolou | cadastrar no ADVBOX | `protocolado <tel> <nº CNJ> --enviar` |
| Toda semana | custo por lead que chegou em `COLETANDO_DADOS` (aceitou a proposta) | Meta Ads + `painel` |

Todos os comandos: `python GESTANTE/main.py <comando>`.

## O que a IA nunca faz (garantido no código)

Não promete resultado, não estima valor, não negocia honorário (o percentual é escrito pelo
sistema), não manda procuração com `[PREENCHER]` e não manda nada sem `servidor --enviar`.
A inicial continua sendo revisada pela Dra. Bruna.
