# Comece aqui

Guia da equipe. Não precisa saber programar: é copiar o comando e apertar Enter.

## 1. Instalar na máquina (uma vez por computador)

1. Instalar o Python 3.11 ou mais novo: https://www.python.org/downloads/
   **Marcar a caixinha "Add Python to PATH"** na primeira tela.
2. Baixar o sistema:
   ```
   git clone https://github.com/pabadvogados-hub/kuster-francisco-advocacia.git
   cd kuster-francisco-advocacia
   ```
3. Rodar o instalador (clique duplo serve):
   ```
   deploy\instalar_windows.bat
   ```
4. Copiar `config\.env.example` para `config\.env` e preencher o que tiver em mãos.
   Só a `ANTHROPIC_API_KEY` é indispensável para começar.
5. Testar sem tocar em nada real:
   ```
   python CONTRATACAO/main.py exemplo
   ```

Para conferir o que está instalado sem mudar nada: `deploy\instalar_windows.bat /checar`.

## 2. O dia a dia, por pessoa

### Bernardo (comercial)

Chegou lead no WhatsApp? Salve a conversa num arquivo .txt e rode:
```
python COMERCIAL/main.py qualificar "conversa.txt"
```
Sai na tela: temperatura do lead, o que ele já contou, **o que perguntar na ligação**,
quais documentos já pedir e os riscos (o principal: saiu há mais de 2 anos = prescrição).

Gravou a ligação? Transcreva:
```
python COMERCIAL/main.py transcrever "ligacao.mp3" --salvar transcricao.txt
```

Mover o lead no funil e ver o quadro:
```
python COMERCIAL/main.py lead "João da Silva" 47999999999 --etapa PROPOSTA
python COMERCIAL/main.py painel
```

### Quando o cliente aceita

```
python CONTRATACAO/main.py novo "transcricao.txt" "CNH.pdf" --cadastro CADASTRO.txt
```
O sistema: lê a ligação, extrai a qualificação da CNH, monta o **Relatório de Triagem**,
cria a pasta do cliente, gera contrato, procuração e declaração preenchidos, e lista o que falta.

Conferiu tudo? Envie:
```
python CONTRATACAO/main.py enviar "CAMINHO DA PASTA DO CLIENTE"
```
Isso manda para assinatura (ZapSign), avisa o cliente no WhatsApp e começa a cobrança dos documentos.
**Se faltar qualquer dado, o envio trava e diz o que falta** - é proposital.

A cobrança dos documentos continua sozinha, 3 vezes por dia:
```
python CONTRATACAO/main.py acompanhar --enviar
```

### Dra. Bruna (revisão)

Ver se o caso já tem prova suficiente:
```
python JUDICIAL/main.py checklist "JOAO DA SILVA"
```
Gerar a minuta da inicial:
```
python JUDICIAL/main.py inicial "JOAO DA SILVA"
```
A minuta vai para a pasta do cliente, em `11 PECAS`, com `[CONFERIR]` em tudo que a IA não tinha
como saber. **A automação não protocola.**

### Controladoria (intimações e prazos)

```
python CONTROLADORIA/main.py varredura --dias 3
python CONTROLADORIA/main.py parados
python CONTROLADORIA/main.py avisos-cliente
```

### Financeiro (a sócia)

```
python FINANCEIRO/main.py cobranca          (prévia; com --enviar manda de verdade)
python FINANCEIRO/main.py inadimplencia
python FINANCEIRO/main.py fechamento
```

## 3. Rotinas automáticas

```
deploy\agendar_tarefas_windows.bat
```
Agenda tudo no Agendador de Tarefas do Windows: cobrança de documentos 3x ao dia, varredura das
intimações às 7h30, conferência da manhã às 8h, cobrança de honorários às 10h e o fechamento no
dia 5. Para tirar: `deploy\agendar_tarefas_windows.bat /remover`.

Os registros ficam em `logs\`.

## 4. Quando der erro

1. A mensagem de erro quase sempre diz o que falta (uma credencial, um arquivo).
2. `--exemplo` roda qualquer módulo com dados fictícios: serve para saber se o problema é o sistema
   ou o caso.
3. O que ainda falta configurar está em `docs/ONBOARDING.md`.
