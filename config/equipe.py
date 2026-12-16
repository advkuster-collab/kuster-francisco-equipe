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
}

# Quem aparece como remetente das tarefas criadas pelas ROTINAS AUTOMATICAS (campo "from" do ADVBOX)
# quando o computador nao tem dono configurado. Comando dado por uma pessoa sai no nome dela: ver
# remetente_maquina() abaixo.
REMETENTE_TAREFAS = 'TITULAR'


def remetente_maquina():
    """ID do ADVBOX de quem usa ESTE computador (pedido do Dr. Alvaro, 16/12/2026: comando dado na
    maquina de outro advogado nao pode sair no nome dele).

    Vem do config/.env da maquina: ADVBOX_USER_RESPONSAVEL = ID do ADVBOX ou nome (ex.: Bruna).
    Configurar com: python deploy/configurar_usuario.py
    Vazio (maquina do Dr. Alvaro, VPS): o remetente padrao acima (REMETENTE_TAREFAS)."""
    import os
    valor = (os.getenv('ADVBOX_USER_RESPONSAVEL') or '').strip()
    if not valor:
        return str(CARGOS.get(REMETENTE_TAREFAS, {}).get('advbox_id') or '')
    if valor.isdigit():
        return valor
    import unicodedata

    def _n(s):
        return ''.join(ch for ch in unicodedata.normalize('NFD', str(s or '').upper()) if not unicodedata.combining(ch))
    alvo = _n(valor)
    achados = {str(c['advbox_id']) for c in CARGOS.values() if c.get('advbox_id') and alvo in _n(c.get('nome'))}
    try:   # inclui quem nao esta em CARGOS (usuarios do ADVBOX)
        from advbox_integration import usuarios_advbox
        achados |= {str(u['id']) for u in usuarios_advbox() if u.get('id') and alvo in _n(u.get('name'))}
    except Exception:
        pass
    if len(achados) == 1:
        return achados.pop()
    motivo = 'mais de uma pessoa com esse nome' if achados else 'ninguem do ADVBOX com esse nome'
    raise ValueError(f'ADVBOX_USER_RESPONSAVEL="{valor}" no config/.env: {motivo}. '
                     'Usar o ID - rodar: python deploy/configurar_usuario.py')


# Quem pode ALTERAR O SISTEMA (codigo, GitHub, VPS, rotinas agendadas) sem pedir aprovacao
# (Dr. Alvaro, 16/12/2026): ele e o Bernardo. Os demais pedem por deploy/pedir_alteracao.py.
PODEM_ALTERAR_SISTEMA = {
    '148502': 'Álvaro Küster',
    '152289': 'Bernardo de Andrade',
}


def pode_alterar_sistema():
    """True so se o dono DESTA maquina (config/.env, preenchido) estiver em PODEM_ALTERAR_SISTEMA.
    Maquina sem dono configurado = nao pode."""
    import os
    if not (os.getenv('ADVBOX_USER_RESPONSAVEL') or '').strip():
        return False
    try:
        return remetente_maquina() in PODEM_ALTERAR_SISTEMA
    except ValueError:
        return False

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
