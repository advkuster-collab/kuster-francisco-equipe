"""
Pessoas do escritorio -> usuarios do ADVBOX.

Preencher o ID de cada um (rodar `python INTEGRACOES/advbox_integration.py` lista
os usuarios e os IDs da conta). Enquanto um ID estiver vazio, a tarefa daquele
cargo nao e criada - o sistema avisa em vez de mandar a tarefa para a pessoa errada.

Nomes tirados da reuniao de 07/10/2026. Sobrenome e e-mail: [CONFERIR].
"""

CARGOS = {
    # Dr. Alvaro: dono, decide estrategia e preco
    'TITULAR':      {'nome': 'Álvaro Küster', 'advbox_id': '148502'},
    # Socia: financeiro (meio periodo)
    'FINANCEIRO':   {'nome': '[CONFERIR] (sócia)', 'advbox_id': ''},
    # Bernardo Andrade: trafego pago + atendimento comercial (liga para o lead)
    'COMERCIAL':    {'nome': 'Bernardo de Andrade', 'advbox_id': '152289'},
    # Dra. Bruna: revisa as minutas de inicial
    'ADV_REVISAO':  {'nome': 'Bruna Caroline Busarello', 'advbox_id': '152285'},
    # Ana: protocolos
    'PROTOCOLO':    {'nome': 'Ana Ketlen Steffens', 'advbox_id': '152319'},
    # Rita Graciani Francisco Aquino: recebe as tarefas de inadimplencia (ver VIAGEM_RITA)
    'RITA':         {'nome': 'Rita Graciani Francisco Aquino', 'advbox_id': '152310'},
    # Fernanda Hammer: assistente juridica, closer do produto de quitacao de financiamento
    # imobiliario (recebe as reunioes que a IA agenda - ver config/imobiliario.py)
    'CLOSER_IMOBILIARIO': {'nome': 'Fernanda Hammer', 'advbox_id': '201314'},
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
    {'marco': 'inicial', 'cargo': 'ADV_REVISAO', 'tipo': 'CONFERIR/REVISAR PETIÇÃO',
     'texto': 'Minuta da inicial pronta para revisao. Resumo do caso e peca na pasta: {pasta}'},
    {'marco': 'protocolo', 'cargo': 'PROTOCOLO', 'tipo': 'PROTOCOLAR AÇÃO',
     'texto': 'Protocolar a inicial revisada. Apos o protocolo, lancar o numero do processo no ADVBOX.'},
]

# Regra do escritorio (reuniao 07/10/2026): so vai para o ADVBOX depois que existe
# numero de processo. Antes disso o caso vive no CRM/Kanban.
SO_ADVBOX_COM_NUMERO_PROCESSO = True

# Processo interno no ADVBOX onde caem as tarefas de lancamento sem card (inadimplencia semanal).
# Preencher com o ID do processo (campo lawsuit do ADVBOX). Vazio = essas tarefas nao sao criadas.
PROCESSO_INTERNO_RITA = ''

# Card interno do ADVBOX para o e-mail de deposito judicial cujo processo nao esta no ADVBOX
# (CONTROLADORIA/depositos_judiciais.py): a tarefa vai para o Dr. Alvaro nesse card.
# Vazio = so aviso no log da rotina.
PROCESSO_INTERNO_DEPOSITOS = '7690463'   # Processo Interno S/N do Dr. Alvaro (cliente Alvaro Kuster)

# Viagem da Rita (pedido do Dr. Alvaro, 23/10/2026): tarefa que cai nesse intervalo vai para ela
# a partir do dia seguinte ao fim da viagem. Vale ate 08/11/2026; depois, apagar este bloco.
VIAGEM_RITA = ('2026-11-02', '2026-11-08')
