"""
Identidade e regras do escritorio.

Tudo que e do escritorio (nome, timbrado, prazos, checklist, pastas) mora aqui,
para a equipe ajustar sem mexer no codigo.

ATENCAO: este arquivo nasceu SEM o briefing preenchido. Os campos marcados com
[CONFERIR] foram deduzidos da reuniao de 07/10/2026 e precisam de confirmacao do
escritorio. Enquanto houver [CONFERIR] em campo usado por um documento, o envio
trava de proposito (ver NUCLEO/docx_kuster.py e CONTRATACAO/envio.py).
"""

ESCRITORIO = {
    'nome': 'Küster & Francisco Advocacia e Consultoria Jurídica',
    'razao_social': 'KÜSTER & FRANCISCO ADVOCACIA E CONSULTORIA JURÍDICA',
    'cnpj': '38.949.535/0001-86',
    'oab_sociedade': 'OAB/SC 5.986',
    'endereco': 'Rua Balduíno Sens, 163, Centro, Ituporanga/SC, CEP 88.400-000',
    'endereco_timbrado': 'Rua Balduíno Sens, 163, Centro',
    'cidade': 'Ituporanga',
    'uf': 'SC',
    'telefone': '[CONFERIR]',          # telefone fixo/comercial que vai no rodape
    'whatsapp': '(47) 98806-8764',
    'email': 'advkusterfrancisco@gmail.com',
    'site': '[CONFERIR]',
    'instagram': '[CONFERIR]',
}

# Advogado titular (assina o contrato pelo escritorio)
TITULAR = {
    'nome': 'Álvaro Küster',
    'oab': 'OAB/SC 47.188',
    'email': 'advkusterfrancisco@gmail.com',
}

# Advogados que constam na procuracao (outorgados).
# FALTA: nome completo e OAB da socia e da Dra. Bruna (revisa as iniciais).
OUTORGADOS = [
    {'nome': 'ÁLVARO KÜSTER', 'oab': 'OAB/SC 47.188'},
    {'nome': '[CONFERIR] SOCIA', 'oab': '[CONFERIR]'},
    {'nome': '[CONFERIR] BRUNA', 'oab': '[CONFERIR]'},
]

# Visual do timbrado. Enquanto o escritorio nao mandar o timbrado oficial (.docx ou PDF
# de uma peca protocolada), estes valores sao um padrao sobrio e o documento sai com o
# aviso de timbrado provisorio.
VISUAL = {
    'fonte': 'Times New Roman',
    'fonte_rodape': 'Calibri',
    'tamanho': 12,
    'cor_destaque': '1F3864',   # azul sobrio - [CONFERIR] cor da marca
    'cor_texto': '20201F',
    'espacamento': 1.5,
    'recuo_primeira_linha_cm': 1.25,
    'timbrado_oficial': False,  # vira True quando config/timbrado_modelo.docx for o do escritorio
}

# Prazos internos do fluxo. Regra dita pelo Dr. Alvaro na reuniao de 07/10/2026:
# as colunas de revisao e de inicial ficam VAZIAS - conferencia diaria pela manha,
# em vez de prazo longo no CRM.
PRAZOS = {
    'ligacao_dias_apos_lead': 0,          # Bernardo liga no mesmo dia
    'documentos_dias_apos_contrato': 1,   # comeca a cobranca de documentos
    'inicial_dias_apos_documentos': 5,    # minuta pronta para a revisao da Dra. Bruna
    'revisao_dias': 1,                    # revisao humana antes do protocolo
}

# Checklist de documentos - acao trabalhista de motorista profissional (caminhoneiro).
# 'pasta' e a subpasta onde o documento fica guardado; 'palavras' reconhece o arquivo pelo nome.
CHECKLIST_DOCUMENTOS = [
    {'id': 'pessoais', 'nome': 'CNH, RG e CPF', 'pasta': '01 DOCUMENTOS PESSOAIS',
     'palavras': ['cnh', 'rg', 'cpf', 'identidade', 'habilitacao'], 'obrigatorio': True},
    {'id': 'endereco', 'nome': 'Comprovante de endereco', 'pasta': '02 COMPROVANTE DE ENDERECO',
     'palavras': ['endereco', 'residencia', 'conta de luz', 'energia', 'agua'], 'obrigatorio': True},
    {'id': 'ctps', 'nome': 'CTPS (fisica e digital) e contrato de trabalho', 'pasta': '03 CTPS E CONTRATO',
     'palavras': ['ctps', 'carteira', 'contrato de trabalho', 'registro'], 'obrigatorio': True},
    {'id': 'holerites', 'nome': 'Holerites / recibos de pagamento', 'pasta': '04 HOLERITES',
     'palavras': ['holerite', 'contracheque', 'recibo', 'demonstrativo', 'pagamento'], 'obrigatorio': True},
    {'id': 'rescisao', 'nome': 'TRCT, aviso previo e guias (se ja saiu)', 'pasta': '05 RESCISAO',
     'palavras': ['trct', 'rescisao', 'aviso previo', 'homologacao', 'seguro desemprego'], 'obrigatorio': False},
    {'id': 'jornada', 'nome': 'Prova de jornada: diario de bordo, rastreador, tacografo, canhotos, CT-e',
     'pasta': '06 JORNADA E VIAGENS',
     'palavras': ['diario', 'bordo', 'rastreador', 'tacografo', 'canhoto', 'cte', 'ct-e', 'manifesto', 'viagem'],
     'obrigatorio': True},
    {'id': 'extratos', 'nome': 'Extrato bancario (salario por fora, diarias, comissoes)', 'pasta': '07 EXTRATOS',
     'palavras': ['extrato', 'bancario', 'pix', 'deposito'], 'obrigatorio': True},
    {'id': 'fgts', 'nome': 'Extrato analitico do FGTS', 'pasta': '08 FGTS',
     'palavras': ['fgts', 'extrato analitico', 'caixa'], 'obrigatorio': True},
    {'id': 'conversas', 'nome': 'Conversas com a empresa (WhatsApp, e-mail, grupo da frota)',
     'pasta': '09 CONVERSAS', 'palavras': ['whatsapp', 'conversa', 'print', 'email', 'grupo'],
     'obrigatorio': False},
    {'id': 'testemunhas', 'nome': 'Testemunhas (nome, telefone e periodo em que trabalharam junto)',
     'pasta': '10 TESTEMUNHAS', 'palavras': ['testemunha'], 'obrigatorio': False},
    {'id': 'procuracao', 'nome': 'Procuracao, contrato e declaracao assinados', 'pasta': '00 CONTRATACAO',
     'palavras': ['procuracao', 'contrato', 'declaracao'], 'obrigatorio': True},
]

# Estrutura da pasta do cliente.
PASTA_AREA = 'TRABALHISTA'
SUBPASTAS_CLIENTE = [
    '00 CONTRATACAO',
    '01 DOCUMENTOS PESSOAIS',
    '02 COMPROVANTE DE ENDERECO',
    '03 CTPS E CONTRATO',
    '04 HOLERITES',
    '05 RESCISAO',
    '06 JORNADA E VIAGENS',
    '07 EXTRATOS',
    '08 FGTS',
    '09 CONVERSAS',
    '10 TESTEMUNHAS',
    '11 PECAS',
    '12 PROTOCOLOS',
]

# Honorarios padrao. [CONFERIR] com o escritorio: a reuniao de 07/10 falou em nao cobrar
# honorario previo de caminhoneiro e trabalhar com exito sobre a condenacao.
HONORARIOS = {
    'modelo': 'exito',
    'percentual_exito': 30,     # [CONFERIR]
    'entrada': 0,
    'observacao': 'Sem honorario previo; percentual sobre o proveito economico. [CONFERIR]',
}
