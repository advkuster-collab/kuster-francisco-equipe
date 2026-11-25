"""
Produto: GESTANTE - estabilidade da empregada gestante (pediu demissao sem assistencia
do sindicato ou foi dispensada gravida).

A IA de atendimento (GESTANTE/) recebe a lead no WhatsApp proprio do produto,
qualifica, apresenta a condicao de honorarios aprovada, coleta os dados da procuracao,
manda o link do Autentique (procuracao + contrato de honorarios no MESMO documento,
como na campanha dos caminhoneiros), confirma a assinatura e cobra os documentos.

Tudo que e decisao do escritorio mora aqui. Campo com [PREENCHER], None ou
'confirmado': False TRAVA o atendimento automatico (o servidor nao sobe com --enviar).
Ver `python GESTANTE/main.py pendencias`.

Pesquisa da tese (21/10/2026) no Drive: 19. DIGITAL > 004 - Campanha gestantes > 001 - Tese e perfil.
"""

PRODUTO = {
    'nome': 'Gestante - Estabilidade',
    # numero do WhatsApp do produto (conexao no GrapeCRM: config/whatsapp.py -> CONEXOES['GESTANTE'])
    'whatsapp': '[PREENCHER]',
    # nome com que a IA se apresenta. Ela SEMPRE diz que e assistente virtual.
    'nome_assistente': 'Assistente virtual da Küster & Francisco',
}

# Advogada que conduz o produto: e a outorgada da procuracao e quem a IA cita.
# Na campanha dos caminhoneiros a outorgada e a Dra. Bruna (PROCURACAO.docx, 14/10/2026).
ADVOGADA = {
    'nome': 'Bruna Caroline Busarello',
    'tratamento': 'Dra. Bruna',
    'qualificacao': 'brasileira, solteira, advogada regularmente inscrita nos quadros da OAB/SC sob n. 34.761',
    'confirmado': False,               # Dr. Alvaro confirmar que a Dra. Bruna conduz tambem este produto
}

# Condicao de honorarios que a IA apresenta e que vai no CH. A IA NAO negocia: so repete isto.
HONORARIOS = {
    'percentual_exito': None,          # [PREENCHER] ex.: 30 (caminhoneiros: 30% sobre o bruto)
    'base': 'sobre os valores brutos auferidos em condenação e/ou acordo',
    'sem_custo_inicial': True,         # nada e cobrado antes do resultado
    'confirmado': False,
}

FECHAMENTO = {
    # True = o contrato gerado espera um "aprovar" da equipe antes do link sair (bom na 1a semana)
    'aprovar_contrato_antes_de_enviar': False,
    # Se a analise dos documentos mostrar que nao ha caso, o escritorio desiste sem custo?
    # None = [CONFERIR]: a IA nao fala disso.
    'sem_caso_sem_custo': None,
}

# Texto que a IA pode usar para explicar, em linguagem simples, o que a lei diz.
# Nunca "voce tem direito", nunca valor. Dr. Alvaro/Dra. Bruna aprovam e marcam confirmado.
EXPLICACAO = {
    'confirmado': False,
    'estabilidade': 'A lei protege o emprego da gestante desde a confirmação da gravidez até 5 meses '
                    'depois do parto. Se ela sai nesse período, a Justiça do Trabalho pode analisar se '
                    'a saída foi válida.',
    'pedido_demissao': 'Quando a gestante pede demissão, a lei exige que isso seja feito com a assistência '
                       'do sindicato (ou do órgão do Ministério do Trabalho). Sem isso, o TST tem considerado '
                       'o pedido inválido.',
    'dispensa': 'Na dispensa sem justa causa, a proteção existe mesmo que a empresa, ou a própria '
                'trabalhadora, ainda não soubesse da gravidez.',
    'prazo': 'Existe um prazo de 2 anos depois da saída da empresa para entrar com a ação.',
}

# Cenarios (para classificar a ficha.cenario; a IA nao fala o nome tecnico para a lead)
CENARIOS = {
    'PEDIU_DEMISSAO': {
        'nome': 'Pedido de demissão sem assistência sindical (Tema 55 TST)',
        'sinais': 'pediu demissão, assinou carta de demissão, "pedi as contas", saiu por vontade própria ou '
                  'porque a empresa pressionou',
        'perguntar': ['se o pedido de demissão foi feito com alguém do sindicato ou só na empresa',
                      'se já sabia da gravidez quando pediu',
                      'por que pediu demissão (se houve pressão da empresa)'],
    },
    'DISPENSADA': {
        'nome': 'Dispensa sem justa causa durante a gravidez',
        'sinais': 'foi mandada embora, demitida, dispensada, "me mandaram embora"',
        'perguntar': ['se a empresa sabia da gravidez', 'se recebeu aviso prévio trabalhado ou indenizado'],
    },
    'EXPERIENCIA': {
        'nome': 'Fim ou rompimento de contrato de experiência grávida (Tema 163 TST)',
        'sinais': 'estava na experiência, contrato de 45/90 dias, "não fui efetivada"',
        'perguntar': ['quanto tempo trabalhou', 'se o contrato terminou no prazo ou foi encerrado antes'],
    },
    'ACORDO': {
        'nome': 'Rescisão por acordo (art. 484-A CLT) grávida',
        'sinais': '"fiz acordo com a empresa", recebeu metade do aviso / 20% do FGTS',
        'perguntar': ['se houve assistência do sindicato'],
    },
}

# Regras de qualificacao. O codigo confere de novo o que a IA marcou.
QUALIFICACAO = {
    'prazo_meses': 24,                 # prescricao bienal (art. 7, XXIX, CF)
    'alerta_prazo_meses': 20,          # a partir daqui e URGENCIA (passa para a equipe)
    # vinculo que a IA atende sozinha (o resto vai para a equipe decidir)
    'vinculos_aceitos': ['CLT', 'DOMESTICA', 'EXPERIENCIA'],
    # cenarios em que a IA pode fechar sozinha
    'cenarios_fecha_sozinha': ['PEDIU_DEMISSAO', 'DISPENSADA', 'EXPERIENCIA'],
}

# Situacoes que a IA passa NA HORA para a equipe (nao fecha sozinha).
PASSA_PARA_EQUIPE = [
    'saída da empresa há 20 meses ou mais (prazo de 2 anos perto de vencer)',
    'dispensa por justa causa',
    'trabalho temporário por agência (Lei 6.019) - tema ainda em definição no TST',
    'sem carteira assinada / PJ / MEI / servidora pública',
    'pedido de demissão FEITO com assistência do sindicato (só caberia vício de consentimento)',
    'rescisão por acordo (484-A)',
    'aborto espontâneo, natimorto ou complicação grave na gravidez',
    'já tem advogado ou processo sobre o mesmo contrato',
    'a lead pede para falar com uma pessoa, está irritada ou já é cliente',
]

# Pastas (Google Drive para computador, conta drivekusterfrancisco@gmail.com).
# PASTA_GESTANTE_RAIZ no .env aponta para a pasta "002 - Clientes" da campanha, ex.:
#   G:\Meu Drive\KF - ESCRITÓRIO\19. DIGITAL\004 - Campanha gestantes\002 - Clientes
# Pasta de cada cliente: NOME COMPLETO - TELEFONE (padrao do POP GERAL).
SUBPASTAS_CLIENTE = [
    '00 CONTRATACAO',
    '01 DOCUMENTOS PESSOAIS',
    '02 COMPROVANTE DE ENDERECO',
    '03 CTPS E CONTRATO',
    '04 RESCISAO E PEDIDO DE DEMISSAO',
    '05 GRAVIDEZ - EXAMES E CERTIDAO',
    '06 HOLERITES',
    '07 FGTS',
    '08 CONVERSAS COM A EMPRESA',
    '09 ATENDIMENTO (CONVERSA COM A IA)',
    '10 PECAS',
    '11 PROTOCOLOS',
]

# Documentos que a IA cobra. 'obrigatorio' = sem ele o caso nao vai para FAZER INICIAL.
DOCUMENTOS = [
    {'id': 'pessoais', 'nome': 'RG e CPF (ou CNH), frente e verso', 'pasta': '01 DOCUMENTOS PESSOAIS',
     'obrigatorio': True},
    {'id': 'endereco', 'nome': 'Comprovante de endereço recente', 'pasta': '02 COMPROVANTE DE ENDERECO',
     'obrigatorio': True},
    {'id': 'ctps', 'nome': 'Carteira de trabalho digital (print ou PDF da tela do contrato)',
     'pasta': '03 CTPS E CONTRATO', 'obrigatorio': True},
    {'id': 'gravidez', 'nome': 'Ultrassom ou exame que mostre a idade da gravidez (ou certidão de nascimento '
                               'do bebê, se já nasceu)',
     'pasta': '05 GRAVIDEZ - EXAMES E CERTIDAO', 'obrigatorio': True},
    {'id': 'rescisao', 'nome': 'Termo de rescisão (TRCT) e a carta de pedido de demissão ou aviso de dispensa',
     'pasta': '04 RESCISAO E PEDIDO DE DEMISSAO', 'obrigatorio': False},
    {'id': 'holerites', 'nome': 'Últimos holerites (contracheques)', 'pasta': '06 HOLERITES',
     'obrigatorio': False},
    {'id': 'fgts', 'nome': 'Extrato do FGTS (app FGTS)', 'pasta': '07 FGTS', 'obrigatorio': False},
    {'id': 'conversas', 'nome': 'Conversas com a empresa sobre a gravidez ou a saída (prints)',
     'pasta': '08 CONVERSAS COM A EMPRESA', 'obrigatorio': False},
]

# Autentique: pasta onde o documento e arquivado (como "PROC - CAMINHONEIROS" no POP 003).
# O id da pasta: `python INTEGRACOES/autentique.py pastas` -> AUTENTIQUE_PASTA_GESTANTE no .env.
AUTENTIQUE = {
    'pasta': 'PROC - GESTANTES',
    # LINK_NO_WHATSAPP = a IA manda o link na propria conversa (recomendado: a lead nao sai do numero);
    # AUTENTIQUE_WHATSAPP = o Autentique manda a mensagem dele (igual ao POP 003 manual).
    'entrega': 'LINK_NO_WHATSAPP',
}

# Colunas do CRM (Kanban do POP GERAL) em que cada status da lead aparece.
CRM_COLUNAS = {
    'NOVO': 'AGUARDANDO',
    'QUALIFICANDO': 'ATENDIMENTO IA',
    'COLETANDO_DADOS': 'ATENDIMENTO IA',
    'AGUARDANDO_APROVACAO': 'ATENDIMENTO IA',
    'CONTRATO_ENVIADO': 'AG ASSINATURA',
    'AG_DOCS': 'AG DOCS',
    'FAZER_INICIAL': 'FAZER INICIAL',
    'HUMANO': 'LIGAR',
    'DESQUALIFICADA': 'PERDIDO',
    'ENCERRADO': 'PERDIDO',
    'PROTOCOLADO': 'SETOR OPERACIONAL',
}

# ADVBOX: so depois do protocolo (regra do escritorio). Igual ao POP 4 dos caminhoneiros.
ADVBOX = {
    'origem': 'DIG TRAB - GESTANTE',   # criar esta origem no ADVBOX antes
    'responsavel': 'ADV_REVISAO',      # cargo em config/equipe.py (grupo de acao: Bruna)
    'fase': 'JUDICIAL',
}

# Quem a automacao avisa (WhatsApp pessoal; vazio = so log/painel)
AVISOS = {
    'equipe_whatsapp': '',             # recebe: passou para humano, contrato assinado, urgencia
    'inicial_whatsapp': '',            # recebe: documentos completos -> FAZER INICIAL (Ana)
}

# Lembretes automaticos (so com servidor --enviar)
LEMBRETES = {
    'assinatura_horas': [4, 24, 72],   # link enviado e nao assinado
    'documentos_horas': [24, 48, 96, 168],
    'silencio_qualificando_horas': [3, 24],
    'janela': ('08:00', '20:00'),      # nao manda lembrete fora deste horario
}
