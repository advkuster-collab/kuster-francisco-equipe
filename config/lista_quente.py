"""
Regras da lista quente (publicos personalizados da Meta a partir do GrapeCRM).

Cada coluna do Grape cai em um grupo. Coluna que nao esta aqui fica de fora
(FIXO KF, casos de terceiros etc.).
"""

# Ja e cliente: vira SEMENTE do lookalike e EXCLUSAO de todo anuncio
COLUNAS_CLIENTE = [
    'AG DOCS',
    'Fechado - AG para iniciar ação',
    'FAZER INICIAL',
    'REVISÃO FINAL',
    'PROTOCOLAR',
    'PROTOCOLADO',
]

# Conversou e nao fechou: REMARKETING
COLUNAS_QUENTE = [
    'LIGAR',
    'Ligação urgente',
    'Follow-up 1',
    'Follow-up 2',
    'follow-up 3',
    'Reativação do lead',
    'Arquivados',
]

# Quem mandou mensagem ha menos de N dias esta em conversa com a equipe:
# sai do remarketing (o follow-up do POP 004 ja cuida) e entra na exclusao.
DIAS_EM_CONVERSA = 7

# Nomes dos publicos na conta de anuncios
PUBLICOS = {
    'quente':    'KF | Lista quente - conversou e nao fechou (Grape)',
    'clientes':  'KF | Clientes - semente e exclusao (Grape)',
    'exclusao':  'KF | Exclusao - clientes + em conversa (Grape)',
}
LOOKALIKE = {
    'nome': 'KF | Lookalike 1% BR - clientes',
    'pais': 'BR',
    'proporcao': 0.01,
}
# A Meta so cria lookalike com pelo menos 100 pessoas reconhecidas na semente
MINIMO_SEMENTE = 100
