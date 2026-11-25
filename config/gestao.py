"""
Regras do painel do escritorio (GESTAO/main.py escritorio). So leitura no ADVBOX.

Tudo que decide "de quem e" um numero fica aqui, para ajustar sem mexer no codigo.
Nomes comparados sem acento e sem diferenciar maiusculas.
"""

# ---------------------------------------------------------------- pessoas
# Card em que a assistente e responsavel conta para o advogado dela (Dr. Alvaro, 24/11/2026:
# "Fernanda Hammer nao tem carteira propria, pois trabalha em casos meus").
CONTA_PARA = {
    'FERNANDA HAMMERSCHMIDT': 'ALVARO KÜSTER',
    # assistente da Dra. Bruna: mesma logica (confirmado pelo Dr. Alvaro em 24/11/2026)
    'ANA KETLEN STEFFENS': 'BRUNA CAROLINE BUSARELLO',
}

# Quem aparece no filtro "advogado" (nome no ADVBOX -> nome curto no painel)
ADVOGADOS = {
    'ALVARO KÜSTER': 'Álvaro',
    'RITA GRACIANI FRANCISCO AQUINO': 'Rita',
    'BRUNA CAROLINE BUSARELLO': 'Bruna',
    'FERNANDA RUBIA SELHORST': 'Fernanda Rúbia',
    'BIANKA MEURER': 'Bianka',
    'DANIELA FRANÇA GUIMARÃES': 'Daniela',
    'TÂNIA MARIA PRETTI': 'Tânia',
    'KELLY HILLESSHEIM MEES GONÇALVES': 'Kelly',
}

# Centro de custo do lancamento financeiro -> advogado. "ESCRITÓRIO" nao e de ninguem:
# nesse caso o lancamento vai para o responsavel do processo vinculado (se houver).
# O centro "FERNANDA" e da Fernanda Rubia (Dr. Alvaro, 24/11/2026).
CENTRO_CUSTO = {
    'BIANKA': 'Bianka',
    'BRUNA': 'Bruna',
    'DANIELA/TÂNIA': 'Daniela/Tânia',
    'FERNANDA': 'Fernanda Rúbia',
    'KELLY': 'Kelly',
    'ÉLICA': 'Élica',
}

# ---------------------------------------------------------------- digital x offline
# Digital caminhoneiro = cliente com esta origem no ADVBOX, ou lancamento nestas categorias.
ORIGEM_DIGITAL = ('DIG TRAB - CAMINHONEIRO',)
CATEGORIAS_DIGITAL = ('HONORÁRIOS DIGITAL CONTRATUAL', 'HONORÁRIOS DIGITAL ÊXITO')

# ---------------------------------------------------------------- iniciais protocoladas
# Tipos de tarefa que marcam "inicial protocolada". O mesmo processo conta uma vez so
# (a primeira baixa dentro do periodo).
TAREFAS_PROTOCOLO_INICIAL = ('INICIAL PROTOCOLADA', 'PROTOCOLAR AÇÃO')
# No digital o processo e cadastrado no ADVBOX ja protocolado (com numero) e sem tarefa de protocolo:
# conta a data do cadastro, salvo se o card ainda estiver numa destas etapas.
ETAPAS_ANTES_DO_PROTOCOLO = ('FECHADO/AGUARDANDO DOCUMENTO', 'ATENDIMENTO')

# ---------------------------------------------------------------- financeiro
# Categorias que contam como honorario (comeca com):
PREFIXO_HONORARIOS = 'HONORÁRIOS'
# Lancamentos que nao sao entrada nem saida da operacao (movimento entre contas, aplicacao, saldo).
# "PAGAMENTO DE FATURA" (cartao) fica DENTRO: e saida de verdade.
CATEGORIAS_FORA_DO_CAIXA = (
    'TRANSFERÊNCIA ENTRE CONTAS', 'APLICAÇÕES FINANCEIRAS', 'APLICAÇÃO', 'SALDO INICIAL',
    'RENDIMENTO APLICAÇÃO',
)

# ---------------------------------------------------------------- historico
# Quantos meses para tras o painel guarda (tarefas e lancamentos). Meses fechados ficam em
# cache em SAIDA/gestao/cache; so os 2 ultimos sao relidos do ADVBOX a cada geracao.
MESES_HISTORICO = 12
