"""
Produto: QUITACAO DE FINANCIAMENTO IMOBILIARIO.

A IA de atendimento (IMOBILIARIO/) recebe o lead no WhatsApp proprio do produto,
faz a pre-qualificacao e agenda a reuniao online (Google Meet) com a closer,
Fernanda Hammer, direto na agenda dela.

Tudo que e decisao do escritorio mora aqui. Campo com [PREENCHER] ou
'confirmado': False TRAVA o atendimento automatico (o servidor nao sobe com --enviar).
Ver `python IMOBILIARIO/main.py pendencias`.
"""

PRODUTO = {
    'nome': 'Quitação de Financiamento Imobiliário',
    'whatsapp': '(47) 3533-5141',
    # nome com que a IA se apresenta. Ela SEMPRE diz que e assistente virtual.
    'nome_assistente': 'Assistente virtual da Küster & Francisco',
}

# Agenda onde a reuniao e marcada: a do e-mail do escritorio (decisao do Dr. Alvaro, 21/10/2026).
# Autorizar com ESTA conta: python INTEGRACOES/google_agenda.py autorizar
AGENDA = {
    'conta': 'advkusterfrancisco@gmail.com',
}

CLOSER = {
    'nome': 'Fernanda Hammer',
    'cargo': 'assistente jurídica',
    # e-mail Google da Fernanda: e convidada no evento da agenda do escritorio e recebe o aviso.
    # Em branco = a reuniao fica so na agenda do escritorio (ela precisa acompanhar por la).
    'email': '[PREENCHER]',
    # WhatsApp pessoal da Fernanda: recebe o resumo do lead quando a reuniao e marcada
    # e quando a IA passa a conversa para humano. Em branco = so o Google Agenda avisa.
    'whatsapp': '',
}

# Agenda da reuniao. Horario de Brasilia (UTC-3, sem horario de verao).
REUNIAO = {
    'duracao_min': 30,
    'intervalo_entre_min': 15,         # folga entre uma reuniao e outra
    'dias_semana': [0, 1, 2, 3, 4],    # 0 = segunda ... 4 = sexta
    'janelas': [('09:00', '12:00'), ('14:00', '18:00')],
    'antecedencia_min_horas': 2,       # nao oferece horario em cima da hora
    'horizonte_dias_uteis': 5,         # oferece horarios dos proximos N dias uteis
    'opcoes_por_vez': 3,               # quantos horarios a IA oferece de uma vez
    # A primeira reuniao e sem custo? None = [CONFERIR]: a IA nao fala de preco nem de
    # gratuidade, diz que a Fernanda explica tudo na reuniao.
    'gratuita': None,
    # O que a IA pede para o lead separar para a reuniao (se tiver a mao, nao e obrigatorio)
    'separar': ['contrato do financiamento', 'último boleto ou extrato do financiamento',
                'laudos médicos e a carta de concessão do INSS, se tiver',
                'carta ou resposta do banco/seguradora, se houver'],
    # A Fernanda precisa confirmar janelas e duracao. Enquanto False, trava.
    'confirmado': False,
}

# O que a IA precisa saber para a Fernanda chegar na reuniao preparada.
# A IA nao precisa de tudo: com o essencial ela ja agenda, o resto vira pergunta da reuniao.
TESES = {
    'SEGURO_MIP': {
        'nome': 'Quitação pelo seguro habitacional (morte ou invalidez por doença/acidente)',
        'sinais': 'morte de um dos compradores; doença ou acidente que impede de voltar à profissão '
                  '(com ou sem aposentadoria); aposentadoria por invalidez; seguradora negou ou nunca foi acionada',
        # Ordem do POP 01 (Drive: 19. DIGITAL > 002 - Campanha quitacao imobiliaria > 005 - POP).
        # Pesquisa TJSC 21/10/2026 + revisao 10/11/2026 (pasta 001 - Tese e jurimetria):
        # ganha quem fica incapaz de forma total e definitiva para a PROFISSAO (nao para qualquer trabalho).
        # Aposentadoria do INSS AJUDA, mas NAO e requisito: lead sem aposentadoria com laudo nao e descartado.
        # Doenca anterior sem exame previo nem ma-fe provada nao impede (Sum. 609 STJ).
        # O que mais derruba e a prescricao de 1 ano: a data do laudo/aposentadoria ou da negativa e essencial.
        'perguntar': ['quem teve o problema (titular, cônjuge, outro comprador do contrato) e se essa pessoa '
                      'entrou com renda no financiamento',
                      'o que aconteceu (doença, acidente, óbito) e QUANDO: antes ou depois de assinar o financiamento',
                      'se consegue voltar a trabalhar na profissão que tinha, e qual era',
                      'se recebe algum benefício do INSS (aposentadoria por invalidez ou auxílio-doença), DESDE QUANDO, '
                      'e se já recebia antes de assinar o financiamento (Res. CNSP 447, art. 7º, § 4º: aí só a morte fica coberta); '
                      'se não recebe, se tem laudo do médico dizendo que não pode mais trabalhar (não é requisito ter benefício)',
                      'banco, ano do contrato e se está pagando em dia',
                      'se já pediram o seguro ao banco/seguradora, QUANDO, e o que responderam',
                      'só se a doença for anterior ao contrato: se o banco pediu exame médico ou questionário de saúde na assinatura'],
        'essencial': ['evento', 'data_evento', 'banco'],
    },
    'REVISIONAL': {
        'nome': 'Revisão do contrato (juros, taxas, seguro embutido)',
        'sinais': 'parcela ou saldo que não baixa; acha os juros altos; tarifas e seguros embutidos; '
                  'saldo maior que o valor financiado depois de anos pagando',
        'perguntar': ['banco e ano do contrato', 'valor financiado e saldo devedor hoje (aproximado)',
                      'valor da parcela e quantas já pagou', 'se está em dia ou atrasado'],
        'essencial': ['banco', 'ano_contrato', 'situacao_pagamento'],
    },
    'FGTS_QUITACAO': {
        'nome': 'Quitação ou amortização com FGTS / quitação antecipada',
        'sinais': 'quer usar o FGTS; banco negou o uso do FGTS; quer quitar antes e quer desconto',
        'perguntar': ['se tem saldo de FGTS e quanto, aproximado', 'se o banco já negou o uso',
                      'saldo devedor hoje (aproximado)'],
        'essencial': ['banco', 'fgts'],
    },
    'FCVS_SFH': {
        'nome': 'Contratos antigos do SFH com cobertura do FCVS',
        'sinais': 'contrato assinado até 1993 mais ou menos; imóvel comprado pela COHAB, '
                  'Caixa ou banco do SFH há muitos anos; "terminei de pagar e não liberam a escritura"',
        'perguntar': ['ano do contrato', 'quem financiou (Caixa, COHAB, outro)',
                      'se já terminou de pagar e o que falta para liberar a escritura'],
        'essencial': ['banco', 'ano_contrato'],
    },
}

# Situacoes que a IA passa NA HORA para a Fernanda (alem de agendar, se der).
URGENCIAS = [
    'leilão do imóvel marcado ou notificação de consolidação da propriedade',
    'ordem de despejo ou imissão na posse',
    'prazo correndo que o lead menciona (audiência, intimação, carta do cartório)',
    'aposentadoria por invalidez ou laudo de incapacidade há mais de 9 meses sem pedido ao seguro '
    '(o prazo é de 1 ano)',
    'negativa da seguradora já recebida (o prazo para ir à Justiça pode estar curto)',
]
