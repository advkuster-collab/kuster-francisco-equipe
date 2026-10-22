"""
Conversas das leads do produto gestante, uma por arquivo:
SAIDA/gestante/leads/<telefone>.json  (SAIDA nao e versionada: tem dado de cliente).

Status da lead (coluna do CRM em config/gestante.py -> CRM_COLUNAS):
  NOVO                  chegou, a IA ainda nao respondeu
  QUALIFICANDO          a IA esta entendendo o caso
  COLETANDO_DADOS       qualificada e aceitou: a IA pede os dados da procuracao
  AGUARDANDO_APROVACAO  contrato gerado, esperando a equipe aprovar (FECHAMENTO no config)
  CONTRATO_ENVIADO      link do Autentique enviado, falta assinar
  AG_DOCS               assinou: a IA cobra os documentos
  FAZER_INICIAL         documentos obrigatorios completos -> Ana faz a inicial
  PROTOCOLADO           numero do processo lancado (ja esta no ADVBOX)
  HUMANO                a IA parou e a equipe assumiu
  DESQUALIFICADA        fora do perfil
  ENCERRADO             sem interesse, spam, fora do produto
Modo 'IA' = a IA responde. Modo 'HUMANO' = a IA so registra e fica quieta.
"""
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

PASTA = os.path.join(ambiente.SAIDA, 'gestante', 'leads')
STATUS = ['NOVO', 'QUALIFICANDO', 'COLETANDO_DADOS', 'AGUARDANDO_APROVACAO', 'CONTRATO_ENVIADO', 'AG_DOCS',
          'FAZER_INICIAL', 'PROTOCOLADO', 'HUMANO', 'DESQUALIFICADA', 'ENCERRADO']


def usar_pasta(nome):
    """Modo sombra e simulacao gravam em pasta separada: nao misturam com lead atendida de verdade."""
    global PASTA
    PASTA = os.path.join(ambiente.SAIDA, 'gestante', nome)


def agora():
    return datetime.now().strftime('%d/%m/%Y %H:%M')


def _digitos(telefone):
    return ''.join(c for c in str(telefone) if c.isdigit())


def _arquivo(telefone):
    return os.path.join(PASTA, _digitos(telefone) + '.json')


def carregar(telefone, nome=''):
    try:
        with open(_arquivo(telefone), encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {'telefone': _digitos(telefone), 'nome_whatsapp': nome, 'criado': agora(), 'atualizado': agora(),
                'status': 'NOVO', 'modo': 'IA', 'temperatura': '', 'ficha': {}, 'dados_procuracao': {},
                'historico': [], 'contrato': {}, 'documentos': {}, 'pasta': '', 'lembretes': {},
                'do_anuncio': False, 'ids_vistos': [], 'ultima_msg_lead': ''}


def salvar(lead):
    os.makedirs(PASTA, exist_ok=True)
    lead['atualizado'] = agora()
    lead['ids_vistos'] = lead.get('ids_vistos', [])[-100:]
    tmp = _arquivo(lead['telefone']) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(lead, f, ensure_ascii=False, indent=2)
    os.replace(tmp, _arquivo(lead['telefone']))


def registrar(lead, de, texto):
    """de: 'lead', 'ia', 'equipe' ou 'sistema'."""
    lead.setdefault('historico', []).append({'de': de, 'texto': texto, 'quando': agora()})
    if de == 'lead':
        lead['ultima_msg_lead'] = datetime.now().isoformat(timespec='seconds')


def todos():
    if not os.path.isdir(PASTA):
        return []
    leads = []
    for nome in os.listdir(PASTA):
        if nome.endswith('.json'):
            with open(os.path.join(PASTA, nome), encoding='utf-8') as f:
                leads.append(json.load(f))
    return leads


def por_documento_autentique(doc_id):
    return next((l for l in todos() if (l.get('contrato') or {}).get('autentique_id') == doc_id), None)
