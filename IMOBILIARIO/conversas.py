"""
Conversas dos leads do produto imobiliario, uma por arquivo:
SAIDA/imobiliario/leads/<telefone>.json  (SAIDA nao e versionada: tem dado de cliente).

Status do lead:
  NOVO                 chegou, a IA ainda nao respondeu
  QUALIFICANDO         a IA esta fazendo as perguntas
  HORARIOS_OFERECIDOS  a IA mandou as opcoes de horario
  AGENDADO             reuniao marcada na agenda da closer
  HUMANO               a IA parou e a closer assumiu (urgencia, pedido do lead, remarcacao)
  ENCERRADO            fora do produto, sem interesse ou spam
Modo 'IA' = a IA responde. Modo 'HUMANO' = a IA so registra e fica quieta.
"""
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

PASTA = os.path.join(ambiente.SAIDA, 'imobiliario', 'leads')
STATUS = ['NOVO', 'QUALIFICANDO', 'HORARIOS_OFERECIDOS', 'AGENDADO', 'HUMANO', 'ENCERRADO']


def usar_pasta(nome):
    """Modo sombra e simulacao gravam em pasta separada: nao misturam com lead atendido de verdade."""
    global PASTA
    PASTA = os.path.join(ambiente.SAIDA, 'imobiliario', nome)


def agora():
    return datetime.now().strftime('%d/%m/%Y %H:%M')


def _arquivo(telefone):
    return os.path.join(PASTA, ''.join(c for c in str(telefone) if c.isdigit()) + '.json')


def carregar(telefone, nome=''):
    try:
        with open(_arquivo(telefone), encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {'telefone': ''.join(c for c in str(telefone) if c.isdigit()), 'nome_whatsapp': nome,
                'criado': agora(), 'atualizado': agora(), 'status': 'NOVO', 'modo': 'IA',
                'temperatura': '', 'ficha': {}, 'historico': [], 'horarios_oferecidos': [],
                'reuniao': {}, 'do_anuncio': False, 'ids_vistos': [], 'anexos': []}


def salvar(lead):
    os.makedirs(PASTA, exist_ok=True)
    lead['atualizado'] = agora()
    lead['ids_vistos'] = lead.get('ids_vistos', [])[-100:]
    tmp = _arquivo(lead['telefone']) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(lead, f, ensure_ascii=False, indent=2)
    os.replace(tmp, _arquivo(lead['telefone']))


def registrar(lead, de, texto):
    """de: 'lead', 'ia' ou 'equipe'."""
    lead.setdefault('historico', []).append({'de': de, 'texto': texto, 'quando': agora()})


def todos():
    if not os.path.isdir(PASTA):
        return []
    leads = []
    for nome in os.listdir(PASTA):
        if nome.endswith('.json'):
            with open(os.path.join(PASTA, nome), encoding='utf-8') as f:
                leads.append(json.load(f))
    return leads
