"""
Espelho da lead no CRM (Kanban do POP GERAL).

O CRM proprio do escritorio (Gabriel) ainda nao tem API documentada. Enquanto isso:
- toda mudanca de status grava SAIDA/gestante/crm.json (o painel le daqui);
- se CRM_WEBHOOK_URL estiver no .env, faz POST com o JSON abaixo - e o contrato que o
  Gabriel implementa do lado do CRM para mover o card sozinho:

    {"produto": "GESTANTE", "telefone": "5547...", "nome": "...", "coluna": "AG DOCS",
     "status": "AG_DOCS", "pasta": "G:/.../NOME - 5547...", "resumo": "...", "quando": "dd/mm/aaaa hh:mm"}

    header: X-Segredo: <CRM_WEBHOOK_SEGREDO>
"""
import json
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

from config.gestante import CRM_COLUNAS  # noqa: E402

log = logging.getLogger('gestante')
ARQUIVO = os.path.join(ambiente.SAIDA, 'gestante', 'crm.json')


def coluna(status):
    return CRM_COLUNAS.get(status, status)


def mover(lead, resumo='', ativo=True):
    """Registra a coluna atual. ativo=False (simulacao/sombra) so grava local."""
    nome = (lead.get('dados_procuracao') or {}).get('nome') or (lead.get('ficha') or {}).get('nome') \
        or lead.get('nome_whatsapp') or ''
    registro = {'produto': 'GESTANTE', 'telefone': lead['telefone'], 'nome': nome,
                'coluna': coluna(lead.get('status')), 'status': lead.get('status'),
                'pasta': lead.get('pasta') or '', 'resumo': resumo, 'quando': lead.get('atualizado') or ''}
    if lead.get('_coluna_crm') == registro['coluna']:
        return
    lead['_coluna_crm'] = registro['coluna']
    if not ativo:
        return
    try:
        os.makedirs(os.path.dirname(ARQUIVO), exist_ok=True)
        try:
            with open(ARQUIVO, encoding='utf-8') as f:
                quadro = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            quadro = {}
        quadro[lead['telefone']] = registro
        with open(ARQUIVO, 'w', encoding='utf-8') as f:
            json.dump(quadro, f, ensure_ascii=False, indent=2)
    except OSError as e:
        log.warning('crm.json nao gravado: %s', e)
    url = os.getenv('CRM_WEBHOOK_URL', '').strip()
    if url:
        import requests
        try:
            requests.post(url, json=registro, timeout=15,
                          headers={'X-Segredo': os.getenv('CRM_WEBHOOK_SEGREDO', '')})
        except requests.RequestException as e:
            log.warning('CRM nao avisado (%s): %s', lead['telefone'], e)
