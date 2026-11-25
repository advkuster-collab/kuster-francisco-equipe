"""
Coleta dos numeros do painel de gestao - SOMENTE LEITURA em todas as fontes.

  Meta Ads   gasto, impressoes, cliques, leads e CPL (por dia, por campanha, por anuncio)
  GrapeCRM   contatos novos por dia (tickets criados) e a foto do funil (cards por coluna)
  ADVBOX     tarefas concluidas (controladoria despachada), contratos de honorarios
             concluidos (contratos fechados) e tarefas atrasadas
  DJEN       resumo da controladoria gerado pela VPS (varredura 07:30), baixado por scp
             (VPS_SSH no config/.env); sem VPS, le SAIDA/controladoria local

Cada fonte e independente: se uma falhar, o painel sai com as outras e mostra o erro.
Nada aqui grava em sistema externo.
"""
import glob
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# tipos de tarefa do ADVBOX que nao sao trabalho despachado (anotacao e aviso automatico)
TIPOS_NAO_TAREFA = ('COMENTARIO', 'ALERTA DE TAREFA EXCLUIDA')
TIPO_CONTRATO = 'CONTRATO DE HONORARIOS'

# colunas do Grape que contam como "fechou contrato" (comparadas sem emoji/acento/caixa)
COLUNAS_FECHADO = ('fechado', 'fazer inicial', 'revisao final', 'protocolar', 'protocolado')

# campanha: limites para os alertas automaticos
FREQUENCIA_ALTA = 3.0
CTR_BAIXO = 0.8          # %
GASTO_SEM_LEAD_X_CPL = 2  # anuncio que gastou 2x o CPL medio sem nenhum lead


def norm(txt):
    t = unicodedata.normalize('NFKD', str(txt or ''))
    t = ''.join(c for c in t if not unicodedata.combining(c))
    t = ''.join(c for c in t if c.isalnum() or c.isspace())
    return ' '.join(t.upper().split())


def _dia(txt):
    try:
        return date.fromisoformat(str(txt)[:10])
    except (TypeError, ValueError):
        return None


def _f(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _serie_vazia(inicio, dias):
    return {(inicio + timedelta(days=n)).isoformat(): 0 for n in range(dias)}


# ============================================================
# META ADS
# ============================================================

def _linha_meta(r, meta):
    acoes = r.get('actions')
    gasto = _f(r.get('spend'))
    leads = meta.leads(acoes)
    imp = int(_f(r.get('impressions')))
    cliques = int(_f(r.get('inline_link_clicks') or r.get('clicks')))
    return {
        'gasto': gasto, 'impressoes': imp, 'alcance': int(_f(r.get('reach'))), 'cliques': cliques,
        'ctr': (cliques / imp * 100) if imp else 0.0, 'cpc': (gasto / cliques) if cliques else 0.0,
        'frequencia': _f(r.get('frequency')), 'leads': leads, 'cpl': (gasto / leads) if leads else None,
        'conversas': meta.conversas(acoes), 'formularios': meta.formularios(acoes),
    }


def coletar_meta(hoje, dias):
    import meta_ads_integration as meta
    if not meta.configurado():
        return {'erro': 'META_ACCESS_TOKEN / META_AD_ACCOUNT_ID nao configurados em config/.env'}
    inicio = hoje - timedelta(days=dias - 1)
    ini, fim = inicio.isoformat(), hoje.isoformat()
    print('   Meta Ads: lendo campanhas e insights...')

    diario = {k: {'gasto': 0.0, 'leads': 0, 'impressoes': 0, 'cliques': 0} for k in _serie_vazia(inicio, dias)}
    for r in meta.insights(level='account', desde=ini, ate=fim, time_increment=1,
                           campos='spend,impressions,inline_link_clicks,actions'):
        k = r.get('date_start')
        if k in diario:
            diario[k] = {'gasto': _f(r.get('spend')), 'leads': meta.leads(r.get('actions')),
                         'impressoes': int(_f(r.get('impressions'))),
                         'cliques': int(_f(r.get('inline_link_clicks')))}

    status = {c['id']: c for c in meta.listar_campanhas()}

    def por_nivel(level, desde, ate):
        saida = []
        for r in meta.insights(level=level, desde=desde, ate=ate):
            item = _linha_meta(r, meta)
            item.update({'campanha': r.get('campaign_name', ''), 'campanha_id': r.get('campaign_id'),
                         'conjunto': r.get('adset_name', ''), 'anuncio': r.get('ad_name', '')})
            c = status.get(r.get('campaign_id')) or {}
            item['status'] = c.get('effective_status', '')
            saida.append(item)
        return sorted(saida, key=lambda x: -x['gasto'])

    sete = (hoje - timedelta(days=6)).isoformat()
    ant_ini, ant_fim = (hoje - timedelta(days=13)).isoformat(), (hoje - timedelta(days=7)).isoformat()
    campanhas = por_nivel('campaign', ini, fim)
    campanhas_7 = {c['campanha_id']: c for c in por_nivel('campaign', sete, fim)}
    for c in campanhas:
        c['ult7'] = campanhas_7.get(c['campanha_id'])
    anuncios = por_nivel('ad', ini, fim)

    def total(linhas):
        g = sum(x['gasto'] for x in linhas)
        l = sum(x['leads'] for x in linhas)
        return {'gasto': g, 'leads': l, 'cpl': (g / l) if l else None}

    semana = total([{'gasto': v['gasto'], 'leads': v['leads']} for k, v in diario.items() if k >= sete])
    anterior = total([_linha_meta(r, meta) for r in
                      meta.insights(level='account', desde=ant_ini, ate=ant_fim,
                                    campos='spend,impressions,inline_link_clicks,actions')])
    ativas = [c for c in status.values() if c.get('effective_status') == 'ACTIVE']
    return {
        'diario': diario, 'campanhas': campanhas, 'anuncios': anuncios,
        'periodo': total(campanhas), 'semana': semana, 'semana_anterior': anterior,
        'ativas': [{'nome': c.get('name'), 'orcamento_dia': _f(c.get('daily_budget')) / 100} for c in ativas],
        'analise': analisar_campanhas(campanhas, anuncios, semana, anterior),
    }


def _brl(v):
    return 'R$ ' + f'{v:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def analisar_campanhas(campanhas, anuncios, semana, anterior):
    """Leitura objetiva dos numeros (regras fixas, sem IA). Cada item: (nivel, texto)."""
    obs = []
    com_lead = [c for c in campanhas if c['leads']]
    gasto_total = sum(c['gasto'] for c in campanhas) or 0
    leads_total = sum(c['leads'] for c in campanhas) or 0
    cpl_medio = (gasto_total / leads_total) if leads_total else None

    if semana['cpl'] and anterior['cpl']:
        var = (semana['cpl'] / anterior['cpl'] - 1) * 100
        nivel = 'bom' if var <= -10 else ('ruim' if var >= 15 else 'neutro')
        obs.append((nivel, f"CPL dos últimos 7 dias {_brl(semana['cpl'])} contra {_brl(anterior['cpl'])} "
                           f"na semana anterior ({var:+.0f}%)."))
    elif semana['gasto'] and not semana['leads']:
        obs.append(('ruim', f"{_brl(semana['gasto'])} gastos nos últimos 7 dias sem nenhum lead."))

    if len(com_lead) >= 2:
        melhor = min(com_lead, key=lambda c: c['cpl'])
        pior = max(com_lead, key=lambda c: c['cpl'])
        obs.append(('bom', f"Melhor CPL: {melhor['campanha']} ({_brl(melhor['cpl'])}, {melhor['leads']} leads)."))
        if pior['cpl'] > melhor['cpl'] * 1.5:
            obs.append(('ruim', f"Pior CPL: {pior['campanha']} ({_brl(pior['cpl'])}), "
                                f"{pior['cpl'] / melhor['cpl']:.1f}x o melhor. Avaliar realocar verba."))

    for c in campanhas:
        if gasto_total and leads_total:
            fatia_gasto = c['gasto'] / gasto_total
            fatia_lead = c['leads'] / leads_total
            if fatia_gasto >= 0.2 and fatia_lead < fatia_gasto * 0.6:
                obs.append(('ruim', f"{c['campanha']}: leva {fatia_gasto:.0%} da verba e traz só "
                                    f"{fatia_lead:.0%} dos leads."))
        if c['frequencia'] >= FREQUENCIA_ALTA:
            obs.append(('ruim', f"{c['campanha']}: frequência {c['frequencia']:.1f} - público saturando, "
                                "trocar criativo ou ampliar público."))
        if c['impressoes'] > 2000 and c['ctr'] < CTR_BAIXO:
            obs.append(('ruim', f"{c['campanha']}: CTR de link {c['ctr']:.2f}% - criativo/chamada fraca."))

    if cpl_medio:
        for a in anuncios:
            if not a['leads'] and a['gasto'] >= cpl_medio * GASTO_SEM_LEAD_X_CPL:
                obs.append(('ruim', f"Anúncio \"{a['anuncio']}\" ({a['campanha']}) gastou {_brl(a['gasto'])} "
                                    "sem nenhum lead: candidato a pausar."))
        bons = sorted((a for a in anuncios if a['leads'] >= 3), key=lambda a: a['cpl'])[:2]
        for a in bons:
            obs.append(('bom', f"Anúncio campeão: \"{a['anuncio']}\" - {a['leads']} leads a {_brl(a['cpl'])}."))
    obs.append(('neutro', 'A automação só lê: qualquer mudança de verba, pausa ou criativo é feita por '
                          'pessoa no Gerenciador de Anúncios.'))
    return obs


# ============================================================
# GRAPE CRM
# ============================================================

def coletar_grape(hoje, dias):
    import grape
    if not grape.configurado():
        return {'erro': 'GRAPE_TOKEN nao configurado em config/.env'}
    print('   GrapeCRM: lendo quadros, colunas e tickets...')
    quadros = {q['id']: q['name'].strip() for q in grape.quadros()}
    colunas = grape.colunas()
    nome_col = {c['id']: c['title'].strip() for c in colunas}
    quadro_col = {c['id']: quadros.get(c.get('board_id'), '') for c in colunas}
    todos = [t for t in grape.tickets() if '@g.us' not in str(t.get('contact_phone') or '')]

    inicio = hoje - timedelta(days=dias - 1)
    serie = _serie_vazia(inicio, dias)
    coorte = Counter()
    for t in todos:
        d = _dia(t.get('created_at'))
        if d and d.isoformat() in serie:
            serie[d.isoformat()] += 1
            coorte[nome_col.get(t.get('kanban_column_id'), 'Sem coluna')] += 1

    funil = []
    for c in colunas:
        quadro = quadros.get(c.get('board_id'), '')
        if norm(quadro) in ('FIXO KF',):
            continue
        n = sum(1 for t in todos if t.get('kanban_column_id') == c['id'])
        funil.append({'quadro': quadro, 'coluna': c['title'].strip(), 'cards': n})

    def e_fechado(col):
        return any(k.upper() in norm(col) for k in COLUNAS_FECHADO)

    fechados_coorte = sum(v for k, v in coorte.items() if e_fechado(k))
    novos = sum(serie.values())
    return {
        'leads_dia': serie, 'funil': funil,
        'coorte': dict(coorte.most_common()), 'coorte_fechados': fechados_coorte,
        'conversao_coorte': (fechados_coorte / novos) if novos else None,
        'fechado_aguardando': sum(f['cards'] for f in funil if norm(f['coluna']).startswith('FECHADO')),
        'total_tickets': len(todos),
        '_quadro_col': quadro_col,
    }


# ============================================================
# ADVBOX
# ============================================================

def _tarefas(**filtros):
    import advbox_integration as advbox
    sys_path_controladoria()
    import comum
    print(f'   ADVBOX: lendo tarefas {filtros}...')
    return [comum.normalizar_tarefa(t) for t in advbox.listar_tarefas_ritmado(**filtros)]


def sys_path_controladoria():
    import sys
    p = os.path.join(RAIZ, 'CONTROLADORIA')
    if p not in sys.path:
        sys.path.insert(0, p)


def _nome_pessoa(n):
    return ' '.join(w.capitalize() if len(w) > 2 else w.lower() for w in str(n or '').split()) or 'Sem responsável'


def coletar_advbox(hoje, dias):
    if not (os.getenv('ADVBOX_API_TOKEN') or '').strip():
        return {'erro': 'ADVBOX_API_TOKEN nao configurado em config/.env'}
    inicio = hoje - timedelta(days=dias - 1)
    concluidas = _tarefas(completed_start=inicio.isoformat(), completed_end=hoje.isoformat())
    # o ADVBOX aceita no maximo 1 ano por consulta: duas janelas cobrem 2 anos de pendencias
    corte = hoje - timedelta(days=330)
    abertas = {t['id']: t for t in
               _tarefas(date_start=(corte - timedelta(days=364)).isoformat(),
                        date_end=(corte - timedelta(days=1)).isoformat())
               + _tarefas(date_start=corte.isoformat(), date_end=(hoje + timedelta(days=30)).isoformat())}.values()

    # ---- controladoria despachada: cada pessoa que deu baixa conta uma vez
    serie = _serie_vazia(inicio, dias)
    por_pessoa = defaultdict(lambda: {'hoje': 0, 'semana': 0, 'periodo': 0})
    por_tipo = Counter()
    contratos_dia = _serie_vazia(inicio, dias)
    contratos = []
    sete = (hoje - timedelta(days=6)).isoformat()
    vistos_contrato = set()
    for t in concluidas:
        tipo = norm(t['tipo'])
        for p in t['pessoas']:
            d = _dia(p['concluida_em'])
            if not d or d.isoformat() not in serie:
                continue
            k = d.isoformat()
            if tipo.startswith(TIPO_CONTRATO):
                if t['id'] not in vistos_contrato:
                    vistos_contrato.add(t['id'])
                    contratos_dia[k] += 1
                    contratos.append({'data': k, 'cliente': t['cliente'] or '(sem cliente vinculado)',
                                      'quem': _nome_pessoa(p['nome'])})
                continue
            if any(tipo.startswith(x) for x in TIPOS_NAO_TAREFA):
                continue
            serie[k] += 1
            por_tipo[t['tipo']] += 1
            pp = por_pessoa[_nome_pessoa(p['nome'])]
            pp['periodo'] += 1
            pp['semana'] += k >= sete
            pp['hoje'] += k == hoje.isoformat()

    # ---- atrasadas: pessoa com a tarefa pendente e data (prazo ou inicio) ja passada
    hoje_iso = hoje.isoformat()
    atrasadas, vence_hoje, prox7, comentarios = [], 0, 0, 0
    atraso_pessoa = defaultdict(lambda: {'atrasadas': 0, 'mais_de_30': 0})
    for t in abertas:
        pend = [p for p in t['pessoas'] if not p['concluida_em']]
        if not pend:
            continue
        tipo = norm(t['tipo'])
        if any(tipo.startswith(x) for x in TIPOS_NAO_TAREFA):
            comentarios += 1
            continue
        ref = t['prazo'] or t['inicio']
        if not ref:
            continue
        if ref == hoje_iso:
            vence_hoje += 1
        elif hoje_iso < ref <= (hoje + timedelta(days=7)).isoformat():
            prox7 += 1
        if ref >= hoje_iso:
            continue
        dias_atraso = (hoje - date.fromisoformat(ref)).days
        nomes = [_nome_pessoa(p['nome']) for p in pend]
        for n in nomes:
            atraso_pessoa[n]['atrasadas'] += 1
            atraso_pessoa[n]['mais_de_30'] += dias_atraso > 30
        atrasadas.append({'tipo': t['tipo'], 'cliente': t['cliente'], 'processo': t['processo'],
                          'data': ref, 'fatal': bool(t['prazo']), 'dias': dias_atraso,
                          'responsaveis': nomes, 'id': t['id'], 'urgente': any(p['urgente'] for p in pend)})
    atrasadas.sort(key=lambda x: (-x['urgente'], -x['dias']))
    faixas = Counter()
    for a in atrasadas:
        faixas['1-7 dias' if a['dias'] <= 7 else '8-30 dias' if a['dias'] <= 30 else
               '31-90 dias' if a['dias'] <= 90 else 'mais de 90 dias'] += 1

    return {
        'despachadas_dia': serie,
        'por_pessoa': dict(sorted(por_pessoa.items(), key=lambda kv: -kv[1]['periodo'])),
        'por_tipo': dict(por_tipo.most_common(10)),
        'contratos_dia': contratos_dia, 'contratos': sorted(contratos, key=lambda c: c['data'], reverse=True),
        'atrasadas': atrasadas,
        'atraso_pessoa': dict(sorted(atraso_pessoa.items(), key=lambda kv: -kv[1]['atrasadas'])),
        'faixas': {k: faixas.get(k, 0) for k in ('1-7 dias', '8-30 dias', '31-90 dias', 'mais de 90 dias')},
        'vence_hoje': vence_hoje, 'proximos_7': prox7, 'comentarios_abertos': comentarios,
    }


# ============================================================
# DJEN (varreduras ja gravadas pela controladoria)
# ============================================================

PAINEL_CONTROLADORIA = os.path.join(RAIZ, 'SAIDA', 'controladoria', 'painel', 'painel_controladoria.json')
PAINEL_CONTROLADORIA_VPS = '/root/automacao/SAIDA/controladoria/painel/painel_controladoria.json'


def _baixar_painel_vps():
    """Traz o resumo que a VPS gera todo dia apos a varredura (07:30). Devolve True se baixou."""
    import subprocess
    destino_ssh = (os.getenv('VPS_SSH') or '').strip()          # ex.: root@1.2.3.4 (config/.env)
    if not destino_ssh:
        return False
    chave = os.path.expanduser((os.getenv('VPS_SSH_CHAVE') or '~/.ssh/id_ed25519_vps').strip())
    os.makedirs(os.path.dirname(PAINEL_CONTROLADORIA), exist_ok=True)
    tmp = PAINEL_CONTROLADORIA + '.baixando'
    cmd = ['scp', '-q', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=15']
    if os.path.exists(chave):
        cmd += ['-i', chave]
    cmd += [f'{destino_ssh}:{PAINEL_CONTROLADORIA_VPS}', tmp]
    print('   DJEN: baixando o resumo da controladoria da VPS...')
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f'   AVISO: VPS inacessivel ({type(e).__name__}); usando a ultima copia local.')
        return False
    if r.returncode != 0 or not os.path.exists(tmp):
        print(f'   AVISO: nao baixou da VPS ({(r.stderr or "").strip()[:120]}); usando a ultima copia local.')
        return False
    os.replace(tmp, PAINEL_CONTROLADORIA)
    return True


def _djen_do_painel(hoje, origem):
    with open(PAINEL_CONTROLADORIA, encoding='utf-8') as fh:
        p = json.load(fh)
    gerado = _dia(p.get('varredura_em'))
    hoje_iso = hoje.isoformat()
    prazos = [{'fatal': i.get('fatal_iso', ''), 'interno': i.get('interno_iso', ''),
               'processo': i.get('processo', ''), 'cliente': i.get('cliente', ''),
               'rotulo': i.get('rotulo') or i.get('categoria', ''), 'responsavel': i.get('responsavel', ''),
               'link': i.get('link', '')}
              for i in p.get('prazos', []) if (i.get('fatal_iso') or '') >= hoje_iso]
    ultima = p.get('hoje', [])
    return {
        'ultima': gerado.isoformat() if gerado else '',
        'ultima_hora': str(p.get('varredura_em') or '')[11:16],
        'dias_sem_varredura': (hoje - gerado).days if gerado else None,
        'publicacoes': len(ultima),
        'por_tipo': dict(Counter(i.get('rotulo') or 'Sem tipo' for i in ultima).most_common()),
        'revisao_manual': sum(1 for i in ultima if i.get('categoria') == 'REVISAO_MANUAL'),
        'internos_vencidos': sum(1 for x in prazos if x['interno'] and x['interno'] < hoje_iso),
        'prazos': sorted(prazos, key=lambda x: (x['interno'] or x['fatal'], x['fatal'])),
        'origem': origem,
    }


def coletar_djen(hoje):
    """Prazos e publicacoes do DJEN. Fonte preferida: o resumo da VPS (varredura diaria 07:30)."""
    baixou = _baixar_painel_vps()
    if os.path.exists(PAINEL_CONTROLADORIA):
        try:
            return _djen_do_painel(hoje, 'VPS' if baixou else 'copia local do resumo da VPS')
        except (OSError, ValueError) as e:
            print(f'   AVISO: resumo da controladoria ilegivel ({e}); lendo as varreduras locais.')
    pasta = os.path.join(RAIZ, 'SAIDA', 'controladoria', 'varreduras')
    arquivos = sorted(f for f in glob.glob(os.path.join(pasta, '*.json')) if 'EXEMPLO' not in f.upper())
    if not arquivos:
        return {'erro': 'nenhuma varredura do DJEN encontrada em SAIDA/controladoria/varreduras'}
    try:
        with open(arquivos[-1], encoding='utf-8') as fh:
            d = json.load(fh)
    except (OSError, ValueError) as e:
        return {'erro': f'varredura ilegivel: {e}'}
    gerado = _dia(d.get('gerado_em')) or _dia(os.path.basename(arquivos[-1]))
    itens = d.get('itens', [])
    prazos = []
    for i in itens:
        if i.get('prazo_nosso') != 'SIM':
            continue
        fatal = i.get('fatal_iso') or ''
        if not fatal:
            m = re.match(r'(\d{2})/(\d{2})/(\d{4})', str(i.get('prazo_fatal') or ''))
            fatal = f'{m[3]}-{m[2]}-{m[1]}' if m else ''
        if fatal and fatal >= hoje.isoformat():
            prazos.append({'fatal': fatal, 'processo': i.get('processo', ''), 'cliente': i.get('cliente', ''),
                           'rotulo': i.get('rotulo') or i.get('categoria', ''), 'responsavel': i.get('responsavel', '')})
    return {'ultima': gerado.isoformat() if gerado else '', 'dias_sem_varredura': (hoje - gerado).days if gerado else None,
            'publicacoes': len(itens), 'prazos': sorted(prazos, key=lambda p: p['fatal']),
            'origem': 'varreduras locais'}


# ============================================================

def coletar(dias=30, hoje=None):
    hoje = hoje or date.today()
    dados = {'gerado_em': datetime.now().isoformat(timespec='seconds'), 'hoje': hoje.isoformat(), 'dias': dias}
    for nome, func in (('meta', lambda: coletar_meta(hoje, dias)), ('grape', lambda: coletar_grape(hoje, dias)),
                       ('advbox', lambda: coletar_advbox(hoje, dias)), ('djen', lambda: coletar_djen(hoje))):
        try:
            dados[nome] = func()
        except Exception as e:  # noqa: BLE001 - uma fonte fora do ar nao derruba o painel
            print(f'   AVISO: {nome} falhou: {type(e).__name__}: {e}')
            dados[nome] = {'erro': f'{type(e).__name__}: {e}'}
    if isinstance(dados.get('grape'), dict):
        dados['grape'].pop('_quadro_col', None)
    return dados
