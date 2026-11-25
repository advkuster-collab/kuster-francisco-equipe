"""
Coleta do painel do ESCRITORIO (geral) - SOMENTE LEITURA no ADVBOX.

  iniciais protocoladas   tarefa de protocolo (config/gestao.py) concluida: quando, quem deu baixa,
                          advogado do processo, tipo de acao, digital ou escritorio
  tarefas atrasadas       pendentes com data ja passada, por pessoa
  honorarios em atraso    receita vencida e nao paga, atribuida ao advogado (centro de custo ou processo)
  financeiro              entradas e saidas pagas (caixa), por categoria e por advogado
  atividade no ADVBOX     horario de cada baixa de tarefa por pessoa (aproximacao do acesso: a API
                          do ADVBOX nao fornece o relatorio de acessos)

Tudo sai como listas "cruas" para a pagina filtrar por periodo, pessoa e digital/escritorio no navegador.
Cache: meses fechados de tarefas concluidas ficam em SAIDA/gestao/cache e nao sao relidos.
"""
import json
import os
import sys
import unicodedata
from datetime import date, datetime, timedelta

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in ('NUCLEO', 'INTEGRACOES', 'config'):
    if os.path.join(RAIZ, p) not in sys.path:
        sys.path.insert(0, os.path.join(RAIZ, p))

import gestao as regras  # noqa: E402  (config/gestao.py)

CACHE = os.path.join(RAIZ, 'SAIDA', 'gestao', 'cache')
TIPOS_NAO_TAREFA = ('COMENTARIO', 'ALERTA DE TAREFA EXCLUIDA')


def norm(txt):
    t = unicodedata.normalize('NFKD', str(txt or ''))
    t = ''.join(c for c in t if not unicodedata.combining(c))
    t = t.replace('–', '-').replace('—', '-')
    return ' '.join(t.upper().split())


def _f(v):
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v or '').strip()
    if ',' in s:  # "4.500,87"
        s = s.replace('.', '').replace(',', '.')
    try:
        return float(s or 0)
    except ValueError:
        return 0.0


def _titulo(nome):
    return ' '.join(w.capitalize() if len(w) > 2 else w.lower() for w in str(nome or '').split()) or 'Sem responsável'


_ADV = {norm(k): v for k, v in regras.ADVOGADOS.items()}
_CONTA = {norm(k): v for k, v in regras.CONTA_PARA.items()}
_CC = {norm(k): v for k, v in regras.CENTRO_CUSTO.items()}
_ORIG_DIG = {norm(o) for o in regras.ORIGEM_DIGITAL}
_CAT_DIG = {norm(c) for c in regras.CATEGORIAS_DIGITAL}
_FORA = {norm(c) for c in regras.CATEGORIAS_FORA_DO_CAIXA}
_PROTO = {norm(t) for t in regras.TAREFAS_PROTOCOLO_INICIAL}


def pessoa(nome):
    """Nome do ADVBOX -> nome curto (advogado) ou nome proprio formatado."""
    return _ADV.get(norm(nome)) or _titulo(nome)


def advogado(nome_responsavel):
    """Responsavel do processo -> advogado dono da carteira (assistente conta para o advogado)."""
    n = norm(nome_responsavel)
    return pessoa(_CONTA.get(n, nome_responsavel)) if n else 'Sem responsável'


# ---------------------------------------------------------------- cache por mes

def _mes(d):
    return d.strftime('%Y-%m')


def _meses(hoje, n):
    """Lista de (inicio, fim) dos ultimos n meses, do mais antigo ao atual (fim limitado a hoje)."""
    saida, ini = [], hoje.replace(day=1)
    for _ in range(n):
        fim = (ini.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        saida.append((ini, min(fim, hoje)))
        ini = (ini - timedelta(days=1)).replace(day=1)
    return list(reversed(saida))


def _concluidas_mes(advbox, ini, fim, hoje, refazer):
    """Tarefas concluidas no mes. Mes fechado ha mais de 1 mes vem do cache."""
    os.makedirs(CACHE, exist_ok=True)
    arq = os.path.join(CACHE, f'concluidas_{_mes(ini)}.json')
    fechado = fim < (hoje.replace(day=1) - timedelta(days=1)).replace(day=1)
    if fechado and not refazer and os.path.exists(arq):
        with open(arq, encoding='utf-8') as fh:
            return json.load(fh)
    print(f'   ADVBOX: tarefas concluidas em {_mes(ini)}...', flush=True)
    dados = advbox.listar_tarefas_ritmado(completed_start=ini.isoformat(), completed_end=fim.isoformat())
    with open(arq, 'w', encoding='utf-8') as fh:
        json.dump(dados, fh, ensure_ascii=False)
    return dados


# ---------------------------------------------------------------- coleta

def _indice_processos(processos):
    ind = {}
    for p in processos:
        clientes = p.get('customers') or []
        if isinstance(clientes, str):
            clientes = []
        origem = {norm(c.get('origin')) for c in clientes}
        dig = bool(origem & _ORIG_DIG) or 'DIG TRAB' in norm(p.get('type'))
        ind[p.get('id')] = {
            'adv': advogado(p.get('responsible')),
            'tipo': (p.get('type') or 'SEM TIPO').strip(),
            'area': (p.get('group') or '').strip(),
            'num': p.get('process_number') or p.get('protocol_number') or '',
            'cli': (clientes[0].get('name') if clientes else '') or '',
            'dig': dig,
            'origem': (clientes[0].get('origin') if clientes else '') or '',
            'ativo': norm(p.get('step')) != 'ARQUIVAMENTO',
            'criado': str(p.get('created_at') or '')[:10],
            'etapa': norm(p.get('stage')),
            'tem_numero': bool(p.get('process_number')),
        }
    return ind


def _tarefa_proc(t, ind):
    lid = t.get('lawsuits_id') or (t.get('lawsuit') or {}).get('id')
    p = ind.get(lid)
    if p:
        return p
    lw = t.get('lawsuit') or {}
    cl = lw.get('customers') or []
    return {'adv': 'Sem processo', 'tipo': '', 'area': '', 'num': lw.get('process_number') or '',
            'cli': (cl[0].get('name') if cl else '') or '', 'dig': False, 'origem': ''}


def _acessos(inicio, hoje, refazer):
    """Registros de acesso (login) da tela Gestao do ADVBOX, pelo robo de GESTAO/acessos_advbox.py.
    Sem sessao, usa o ultimo arquivo baixado e devolve o aviso. Linha: [data, pessoa, ip, 1o login, ultimo, escritorio]."""
    import json
    from collections import defaultdict
    import acessos_advbox as aa
    meses = (hoje.year - inicio.year) * 12 + hoje.month - inicio.month + 1
    aviso = ''
    try:
        linhas = aa.baixar(meses=meses, refazer=refazer, hoje=hoje)
    except Exception as e:
        arq = aa.SAIDA / 'gestao' / 'acessos_advbox.json'
        linhas = json.loads(arq.read_text(encoding='utf-8'))['linhas'] if arq.exists() else []
        gerado = json.loads(arq.read_text(encoding='utf-8'))['gerado'] if arq.exists() else ''
        sem = isinstance(e, aa.SemSessao)
        aviso = ('O ADVBOX pediu login de novo: rode "python GESTAO/main.py acessos-login" e entre uma vez.'
                 if sem else f'Não consegui ler os acessos do ADVBOX ({e}).') + \
                (f' Mostrando os dados baixados em {gerado[8:10]}/{gerado[5:7]}/{gerado[:4]}.' if gerado else '')
        print('   Acessos:', aviso)
    # IP do escritorio = o que 3 ou mais pessoas usaram no mesmo dia (a internet do escritorio muda de IP)
    por_dia = defaultdict(set)
    for d, nome, ip, *_ in linhas:
        por_dia[(d, ip)].add(nome)
    ips_escr = {ip for (d, ip), ns in por_dia.items() if len(ns) >= 3}
    return [[d, pessoa(nome), ip, ini, fim, int(ip in ips_escr)]
            for d, nome, ip, ini, fim in linhas if d >= inicio.isoformat()], aviso


def coletar(meses=None, refazer=False, hoje=None):
    import advbox_integration as advbox
    if not (os.getenv('ADVBOX_API_TOKEN') or '').strip():
        raise SystemExit('ADVBOX_API_TOKEN nao configurado em config/.env')
    hoje = hoje or date.today()
    meses = meses or regras.MESES_HISTORICO
    inicio = _meses(hoje, meses)[0][0]

    print('   ADVBOX: processos...', flush=True)
    ind = _indice_processos(advbox.listar_processos_todos())

    # ---- concluidas (protocolos + atividade)
    concluidas = {}
    for ini, fim in _meses(hoje, meses):
        for t in _concluidas_mes(advbox, ini, fim, hoje, refazer):
            concluidas[t.get('id')] = t
    protocolos, atividade, vistos = [], [], set()
    for t in sorted(concluidas.values(), key=lambda x: min(
            [str(u.get('completed') or '9') for u in (x.get('users') or [])] or ['9'])):
        tipo = norm(t.get('task'))
        if tipo.startswith('ALERTA DE TAREFA EXCLUIDA'):  # aviso automatico, ninguem fez nada
            continue
        p = _tarefa_proc(t, ind)
        for u in t.get('users') or []:
            quando = str(u.get('completed') or '')
            if len(quando) < 16 or quando[:10] < inicio.isoformat():
                continue
            # atividade: baixa de tarefa ou comentario (os dois mostram a pessoa usando o ADVBOX)
            atividade.append([quando[:10], int(quando[11:13]), pessoa(u.get('name')), int(p['dig'])])
            if tipo in _PROTO:
                chave = t.get('lawsuits_id') or t.get('id')
                if chave in vistos:
                    continue
                vistos.add(chave)
                protocolos.append({'d': quando[:10], 'quem': pessoa(u.get('name')), 'adv': p['adv'],
                                   'tipo': p['tipo'], 'area': p['area'], 'proc': p['num'], 'cli': p['cli'],
                                   'dig': int(p['dig'])})

    # ---- digital: o processo so entra no ADVBOX depois do protocolo, ja com numero (regra de 07/10/2026),
    # e nao recebe tarefa PROTOCOLAR ACAO. A inicial conta na data do cadastro do processo.
    pre = {norm(e) for e in regras.ETAPAS_ANTES_DO_PROTOCOLO}
    for lid, p in ind.items():
        if (p['dig'] and p['tem_numero'] and lid not in vistos and p['etapa'] not in pre
                and p['criado'] >= inicio.isoformat()):
            vistos.add(lid)
            protocolos.append({'d': p['criado'], 'quem': 'Cadastro no ADVBOX', 'adv': p['adv'], 'tipo': p['tipo'],
                               'area': p['area'], 'proc': p['num'], 'cli': p['cli'], 'dig': 1})

    # ---- pendentes (atrasadas): o ADVBOX aceita no maximo 1 ano por consulta
    corte = hoje - timedelta(days=330)
    print('   ADVBOX: tarefas pendentes (2 anos)...', flush=True)
    brutas = {t['id']: t for t in
              advbox.listar_tarefas_ritmado(date_start=(corte - timedelta(days=364)).isoformat(),
                                            date_end=(corte - timedelta(days=1)).isoformat())
              + advbox.listar_tarefas_ritmado(date_start=corte.isoformat(), date_end=hoje.isoformat())}
    atrasadas = []
    for t in brutas.values():
        tipo = norm(t.get('task'))
        if any(tipo.startswith(x) for x in TIPOS_NAO_TAREFA):
            continue
        pend = [u for u in (t.get('users') or []) if not u.get('completed')]
        ref = str(t.get('date_deadline') or t.get('date') or '')[:10]
        if not pend or not ref or ref >= hoje.isoformat():
            continue
        p = _tarefa_proc(t, ind)
        atrasadas.append({'d': ref, 'fatal': int(bool(t.get('date_deadline'))), 'tipo': (t.get('task') or '').strip(),
                          'pessoas': sorted({pessoa(u.get('name')) for u in pend}), 'adv': p['adv'],
                          'cli': p['cli'], 'proc': p['num'], 'dig': int(p['dig']),
                          'urg': int(any(u.get('urgent') or u.get('important') for u in pend)), 'id': t.get('id')})

    # ---- financeiro (todas as transacoes: poucas, 1000 por pagina)
    print('   ADVBOX: lancamentos financeiros...', flush=True)
    fin = []
    for t in advbox.listar_transacoes({'date_due_start': '2000-01-01'}):
        cat = (t.get('category') or 'SEM CATEGORIA').strip()
        if norm(cat) in _FORA or t.get('is_internal'):
            continue
        receita = t.get('entry_type') == 'income'
        pago = str(t.get('date_payment') or '')[:10]
        venc = str(t.get('date_due') or '')[:10]
        # guarda o historico do periodo + tudo que estiver em aberto (inadimplencia antiga conta)
        if (pago or venc) < inicio.isoformat() and not (receita and not pago):
            continue
        p = ind.get(t.get('lawsuit_id')) or {}
        cc = norm(t.get('cost_center'))
        adv = _CC.get(cc) or p.get('adv') or ('Escritório (sem processo)' if receita else '')
        fin.append({'e': 'r' if receita else 'd', 'v': venc, 'p': pago, 'val': round(_f(t.get('amount')), 2),
                    'cat': cat, 'hon': int(receita and norm(cat).startswith(norm(regras.PREFIXO_HONORARIOS))),
                    'cc': t.get('cost_center') or '', 'adv': adv, 'cli': t.get('name') or p.get('cli') or '',
                    'proc': t.get('process_number') or p.get('num') or '', 'desc': (t.get('description') or '')[:160],
                    'dig': int(norm(cat) in _CAT_DIG or bool(p.get('dig')))})

    # carteira ativa (processo fora de ARQUIVAMENTO) por advogado
    carteira = [[p['adv'], int(p['dig'])] for p in ind.values() if p['ativo']]

    # origem so importa para separar o digital: aponta caso com origem digital que nao e trabalhista
    suspeitos = [{'cli': p['cli'], 'proc': p['num'], 'tipo': p['tipo'], 'adv': p['adv']} for p in ind.values()
                 if norm(p['origem']) in _ORIG_DIG and 'TRAB' not in norm(p['tipo'])]
    acessos, acessos_aviso = _acessos(inicio, hoje, refazer)
    return {
        'acessos': acessos, 'acessos_aviso': acessos_aviso,
        'gerado_em': datetime.now().isoformat(timespec='seconds'), 'hoje': hoje.isoformat(),
        'inicio': inicio.isoformat(), 'protocolos': protocolos, 'atrasadas': atrasadas, 'fin': fin,
        'atividade': atividade, 'carteira': carteira, 'qualidade': {'processos': len(ind), 'suspeitos': suspeitos,
                                              'digitais': sum(p['dig'] for p in ind.values())},
    }
