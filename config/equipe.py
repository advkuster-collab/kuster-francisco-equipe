"""
Pessoas do escritorio -> usuarios do ADVBOX.

Preencher o ID de cada um (rodar `python INTEGRACOES/advbox_integration.py` lista
os usuarios e os IDs da conta). Enquanto um ID estiver vazio, a tarefa daquele
cargo nao e criada - o sistema avisa em vez de mandar a tarefa para a pessoa errada.

Nomes tirados da reuniao de 07/10/2026. Sobrenome e e-mail: [CONFERIR].
"""

CARGOS = {
    # Dr. Alvaro: dono, decide estrategia e preco
    'TITULAR':      {'nome': 'Álvaro Küster', 'advbox_id': ''},
    # Socia: financeiro (meio periodo)
    'FINANCEIRO':   {'nome': '[CONFERIR] (sócia)', 'advbox_id': ''},
    # Bernardo Andrade: trafego pago + atendimento comercial (liga para o lead)
    'COMERCIAL':    {'nome': 'Bernardo Andrade', 'advbox_id': ''},
    # Dra. Bruna: revisa as minutas de inicial
    'ADV_REVISAO':  {'nome': 'Bruna', 'advbox_id': ''},
    # Ana: protocolos
    'PROTOCOLO':    {'nome': 'Ana', 'advbox_id': ''},
    # Gabriel Duarte Hillesheim: CRM proprio / TI (nao e usuario do ADVBOX, em principio)
    'TI':           {'nome': 'Gabriel Duarte Hillesheim', 'advbox_id': ''},
}

# Quem aparece como remetente das tarefas criadas pela automacao (campo "from" do ADVBOX)
REMETENTE_TAREFAS = 'TITULAR'

# Tarefas que a contratacao abre no ADVBOX (so com --criar-tarefas).
# 'tipo' e o nome (ou parte) do tipo de tarefa cadastrado no ADVBOX do escritorio.
TAREFAS_CONTRATACAO = [
    {'marco': 'documentos', 'cargo': 'COMERCIAL', 'tipo': 'SOLICITAR DOCUMENTOS',
     'texto': 'Cobrar do cliente os documentos que faltam: {faltando}. Pasta: {pasta}'},
    {'marco': 'inicial', 'cargo': 'ADV_REVISAO', 'tipo': 'ELABORAR PECA',
     'texto': 'Minuta da inicial pronta para revisao. Resumo do caso e peca na pasta: {pasta}'},
    {'marco': 'protocolo', 'cargo': 'PROTOCOLO', 'tipo': 'PROTOCOLO',
     'texto': 'Protocolar a inicial revisada. Apos o protocolo, lancar o numero do processo no ADVBOX.'},
]

# Regra do escritorio (reuniao 07/10/2026): so vai para o ADVBOX depois que existe
# numero de processo. Antes disso o caso vive no CRM/Kanban.
SO_ADVBOX_COM_NUMERO_PROCESSO = True
