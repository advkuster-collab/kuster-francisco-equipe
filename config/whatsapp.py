"""
Por qual numero do GrapeCRM cada parte do sistema fala com o cliente.

Decisao do Dr. Alvaro (16/11/2026): a D-API foi abandonada. Toda comunicacao pelo WhatsApp
sai pelo GrapeCRM (INTEGRACOES/whatsapp.py -> INTEGRACOES/grape.py), para a conversa ficar
no ticket do cliente, a vista da equipe.

O valor e o NOME da conexao como aparece no Grape (python INTEGRACOES/grape.py estrutura,
linha "Conexoes"). '[PREENCHER]' trava o envio daquele canal.

Conexoes em 16/11/2026:
    Whatsapp Campanha   (47) 9604-9024   anuncio dos caminhoneiros -> quadro Funil Comercial
    Operacional         (47) 8861-2281   processo andando           -> quadro Operacional
    fixo                (47) 3533-5141   linha fixa do escritorio   -> quadro FIXO KF
"""

CONEXOES = {
    # lead, ligacao, proposta, contrato e cobranca de documentos do caminhoneiro
    'COMERCIAL': 'Whatsapp Campanha',
    # avisos de andamento do processo (CONTROLADORIA) e regua de cobranca (FINANCEIRO)
    'OPERACIONAL': 'Operacional',
    # Dr. Alvaro (17/11/2026): "por enquanto a IA so funciona com o numero COMERCIAL" e "nao usar IA
    # no 3533-5141". O imobiliario apontava para o "fixo" (47) 3533-5141: DESLIGADO ate ele liberar.
    # Para religar: voltar para 'fixo'.
    'IMOBILIARIO': '[PREENCHER] desligado pelo Dr. Alvaro em 17/11/2026 (era: fixo)',
    'GESTANTE': '[PREENCHER]',
}

# Filas do Grape em que a IA do caminhoneiro (pre-atendimento e follow-up) pode falar.
# Ticket de outra fila (Operacional, FIXO KF) e ignorado, mesmo que caia numa coluna do funil.
FILAS_DA_IA = ['Comercial']

# Canal usado quando o codigo nao diz qual
PADRAO = 'COMERCIAL'

# Recebimento (IAs do imobiliario e da gestante): o formato do evento de mensagem do Grape
# ainda nao foi visto ao vivo. Enquanto False, `pendencias` trava o `servidor --enviar`.
# Para destravar: ligar o servidor em modo sombra, mandar mensagem de teste, conferir
# SAIDA/grape_eventos/ contra whatsapp.ler_evento() e so entao mudar para True.
# Conferir tambem se a resposta que a propria IA manda volta como evento 'is_from_me' -
# se voltar, o servidor acharia que a equipe assumiu e pausaria a IA.
EVENTO_GRAPE_CONFERIDO = False
