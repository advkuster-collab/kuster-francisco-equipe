"""
Resumo da controladoria para o painel diario do Dr. Alvaro.

Le as varreduras reais (nao EXEMPLO) em SAIDA/controladoria/varreduras e grava
SAIDA/controladoria/painel/painel_controladoria.json com:
  - hoje:      publicacoes da varredura mais recente
  - prazos:    prazos nossos ainda abertos (fatal >= hoje), de todas as varreduras
  - historico: publicacoes por dia de disponibilizacao, ultimos 30 dias

Nao leva o texto da publicacao (frase_chave): so o necessario para o painel.
Uso: python CONTROLADORIA/main.py painel
"""
import glob
import json
import os
import re
from datetime import date, datetime, timedelta

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA_VARREDURAS = os.path.join(RAIZ, 'SAIDA', 'controladoria', 'varreduras')
PASTA_PAINEL = os.path.join(RAIZ, 'SAIDA', 'controladoria', 'painel')
ARQUIVO = os.path.join(PASTA_PAINEL, 'painel_controladoria.json')

CAMPOS = (
    'id_djen', 'processo', 'cliente', 'parte_contraria', 'tribunal', 'orgao', 'classe',
    'tipo_documento', 'categoria', 'rotulo', 'gravidade', 'confianca', 'polo',
    'prazo_dias', 'prazo_nosso', 'fatal_iso', 'interno_iso', 'dias_uteis_restantes',
    'interno_atrasado', 'evento_tipo', 'evento_data', 'evento_hora', 'providencia',
    'link',
)
DIAS_HISTORICO = 30


def _iso(br):
    try:
        return datetime.strptime(br, '%d/%m/%Y').date().isoformat()
    except (TypeError, ValueError):
        return ''


def _nome(resp):
    """'ALVARO KÜSTER (TITULAR)' -> 'Alvaro Küster'."""
    resp = re.sub(r'\s*\(.*?\)', '', resp or '').strip()
    return resp.title() if resp else 'Sem responsável'


def _item(i, visto_em):
    r = {k: i.get(k, '') for k in CAMPOS}
    r['responsavel'] = _nome(i.get('responsavel'))
    r['disponibilizacao_iso'] = _iso(i.get('data_disponibilizacao'))
    r['visto_em'] = visto_em
    return r


def gerar():
    arquivos = sorted(
        f for f in glob.glob(os.path.join(PASTA_VARREDURAS, '*.json'))
        if 'EXEMPLO' not in os.path.basename(f).upper()
    )
    if not arquivos:
        print('   Nenhuma varredura real encontrada: nada a resumir.')
        return None

    varreduras = []
    for f in arquivos:
        try:
            with open(f, encoding='utf-8') as fh:
                d = json.load(fh)
        except (OSError, ValueError) as e:
            print(f'   AVISO: ignorando {os.path.basename(f)} ({e})')
            continue
        if d.get('exemplo'):
            continue
        varreduras.append(d)
    if not varreduras:
        print('   Nenhuma varredura real legivel.')
        return None
    varreduras.sort(key=lambda d: d.get('gerado_em', ''))
    ultima = varreduras[-1]

    # tudo o que ja foi visto, deduplicado pela publicacao (a mais recente vence)
    todos = {}
    for d in varreduras:
        for i in d.get('itens', []):
            chave = i.get('id_djen') or (i.get('processo'), i.get('data_disponibilizacao'), i.get('tipo_documento'))
            todos[chave] = _item(i, d.get('gerado_em', ''))

    hoje_iso = date.today().isoformat()
    hoje = [_item(i, ultima.get('gerado_em', '')) for i in ultima.get('itens', [])]
    prazos = sorted(
        (i for i in todos.values() if i['prazo_nosso'] == 'SIM' and i['fatal_iso'] and i['fatal_iso'] >= hoje_iso),
        key=lambda i: (i['interno_iso'] or i['fatal_iso'], i['fatal_iso']),
    )

    inicio = date.today() - timedelta(days=DIAS_HISTORICO - 1)
    contagem = {(inicio + timedelta(days=n)).isoformat(): 0 for n in range(DIAS_HISTORICO)}
    for i in todos.values():
        if i['disponibilizacao_iso'] in contagem:
            contagem[i['disponibilizacao_iso']] += 1
    historico = [{'data': k, 'publicacoes': v} for k, v in contagem.items()]

    painel = {
        'gerado_em': datetime.now().isoformat(timespec='seconds'),
        'varredura_em': ultima.get('gerado_em', ''),
        'periodo_dias': (ultima.get('meta') or {}).get('dias'),
        'oabs': (ultima.get('meta') or {}).get('oabs', []),
        'hoje': hoje,
        'prazos': prazos,
        'historico': historico,
    }
    os.makedirs(PASTA_PAINEL, exist_ok=True)
    tmp = ARQUIVO + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(painel, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, ARQUIVO)
    print(f'   Painel: {len(hoje)} publicação(ões) na última varredura, {len(prazos)} prazo(s) em aberto.')
    print(f'   Arquivo: {ARQUIVO}')
    return ARQUIVO
