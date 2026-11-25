"""
Textos que vao para o cliente pelo WhatsApp (GrapeCRM).
Linguagem simples, direta, sem juridiques. O cliente e motorista profissional:
mensagem curta, que da para ler na estrada.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402,F401  (carrega .env e caminhos)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from config.escritorio import ESCRITORIO  # noqa: E402

ASSINATURA = ESCRITORIO['nome']

COMO_MANDAR = {
    'pessoais': 'foto da CNH (frente e verso)',
    'endereco': 'uma conta de luz, água ou telefone recente no seu nome',
    'ctps': 'a carteira de trabalho: as páginas do registro, ou o print da CTPS digital no app',
    'holerites': 'os holerites / recibos de pagamento que você tiver guardado',
    'rescisao': 'o termo de rescisão (TRCT) e o aviso prévio, se você já saiu da empresa',
    'jornada': ('o que mostrar a sua rotina de viagem: diário de bordo, print do rastreador, '
                'disco/ficha do tacógrafo, canhotos de nota, CT-e ou o manifesto'),
    'extratos': 'extrato da conta onde caía o salário (e onde caíam as diárias ou o que era pago por fora)',
    'fgts': 'o extrato analítico do FGTS (dá para tirar no app FGTS, em "Extrato")',
    'conversas': 'prints das conversas com a empresa, com o encarregado ou do grupo da frota',
    'testemunhas': 'nome, telefone e o período em que cada testemunha trabalhou com você',
    'procuracao': 'a procuração assinada (pelo link que mandamos)',
}


def primeiro_nome(nome):
    return (nome or '').split(' ')[0].title() or 'tudo bem'


def lista_faltando(faltando):
    linhas = []
    for i, item in enumerate(faltando, 1):
        if item.get('sensivel'):
            linhas.append(f"{i}. {item['nome']}: não mande por mensagem, a gente pega com você por ligação")
        else:
            linhas.append(f"{i}. {COMO_MANDAR.get(item['id'], item['nome'])}")
    return '\n'.join(linhas)


def assinatura_e_documentos(nome, links, faltando):
    txt = f'Olá, {primeiro_nome(nome)}! Aqui é do {ASSINATURA}.\n\n'
    txt += 'Seus documentos já estão prontos para assinar pelo celular:\n'
    for l in links:
        txt += f"\n{l['documento']}: {l['link']}"
    if faltando:
        txt += ('\n\nPara a gente montar a sua ação, precisamos destes documentos '
                '(pode mandar foto por aqui mesmo):\n\n' + lista_faltando(faltando))
    txt += '\n\nQualquer dúvida, é só responder esta mensagem.'
    return txt


def cobranca_documentos(nome, faltando, toque):
    nome = primeiro_nome(nome)
    if toque == 1:
        abertura = f'Olá, {nome}! Aqui é do {ASSINATURA}. Para darmos andamento no seu caso, ainda faltam:'
    elif toque == 2:
        abertura = (f'{nome}, tudo bem? Seu caso está parado esperando só estes documentos. '
                    'Assim que chegarem, a gente monta a ação:')
    else:
        abertura = (f'{nome}, sem estes documentos a gente não consegue provar as horas que você rodou '
                    'nem o que foi pago por fora. Se estiver difícil conseguir algum, responde aqui que a gente ajuda:')
    return f'{abertura}\n\n{lista_faltando(faltando)}\n\nPode mandar foto por aqui mesmo.'


def documentos_completos(nome):
    return (f'{primeiro_nome(nome)}, recebemos todos os documentos. Obrigado! Agora o seu caso segue para a '
            f'equipe jurídica e em breve você recebe as novidades por aqui.\n\n{ASSINATURA}')
