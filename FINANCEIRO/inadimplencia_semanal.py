"""
Inadimplentes da semana anterior, com uma tarefa no ADVBOX por card (processo).

  python FINANCEIRO/main.py inadimplencia-semanal                   (so leitura: lista e TXT, nada criado)
  python FINANCEIRO/main.py inadimplencia-semanal --criar-tarefas   (cria as tarefas no ADVBOX)
  python FINANCEIRO/main.py inadimplencia-semanal --exemplo         (dados ficticios, nada consultado nem criado)

Fonte: lancamentos de RECEITA no ADVBOX (financeiro) sem data de pagamento e vencidos ate o domingo
da semana anterior. Entra o card que:
  (a) teve parcela vencida na semana anterior (ou numa semana que a rotina nao rodou), ou
  (b) ja foi reportado numa semana anterior e segue com parcela em aberto (volta toda semana ate pagar).
Divida vencida antes disso e ainda nao reportada fica de fora (controle em _controle_cards.json).
Lancamento sem processo (card) nao vira tarefa: vai para a lista "sem card" no TXT.

Agendamento (deploy/agendar_tarefas_windows.bat): seg a sex, 11h. Com --agendado, so roda no
primeiro dia util da semana (segunda, ou o dia util seguinte se a segunda for feriado) e uma
unica vez por semana (marca em SAIDA/). Feriados: CONTROLADORIA/prazos.py + FERIADOS_EXTRAS no .env.
"""
import json
import os
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402,F401  (carrega .env e caminhos)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum as c  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'CONTROLADORIA'))
from prazos import dia_util  # noqa: E402

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'INTEGRACOES'))

from config import equipe  # noqa: E402

TIPO_TAREFA = 'COBRAR HONORÁRIOS'  # tipo existente no ADVBOX: "COBRAR HONORÁRIOS/ENVIAR BOLETO"


def _exemplo(hoje):
    """Lancamentos ficticios (nomes e processos inventados), com datas relativas a hoje."""
    d = lambda n: (hoje + timedelta(days=n)).isoformat()  # noqa: E731
    return [
        {'id': 9001, 'entry_type': 'income', 'name': 'CLIENTE FICTICIO UM', 'amount': 2500.0, 'date_due': d(-5), 'date_payment': None, 'lawsuit_id': 'ex-101', 'is_internal': False},
        {'id': 9002, 'entry_type': 'income', 'name': 'CLIENTE FICTICIO UM', 'amount': 2500.0, 'date_due': d(-12), 'date_payment': None, 'lawsuit_id': 'ex-101', 'is_internal': False},
        {'id': 9003, 'entry_type': 'income', 'name': 'CLIENTE FICTICIO DOIS', 'amount': 1800.0, 'date_due': d(-4), 'date_payment': None, 'lawsuit_id': 'ex-102', 'is_internal': False},
        {'id': 9004, 'entry_type': 'income', 'name': 'CLIENTE FICTICIO TRES', 'amount': 900.0, 'date_due': d(-2), 'date_payment': None, 'lawsuit_id': None, 'is_internal': False},
        {'id': 9005, 'entry_type': 'income', 'name': 'CLIENTE FICTICIO QUATRO', 'amount': 1200.0, 'date_due': d(-5), 'date_payment': d(-4), 'lawsuit_id': 'ex-103', 'is_internal': False},
    ]


def semana_anterior(hoje):
    """Segunda e domingo da semana que terminou antes de hoje."""
    domingo = hoje - timedelta(days=hoje.weekday() + 1)
    return domingo - timedelta(days=6), domingo


def primeiro_dia_util(segunda):
    d = segunda
    while not dia_util(d, contar_recesso=True):
        d += timedelta(days=1)
    return d


def deve_rodar_agora(hoje):
    """Com --agendado: so no primeiro dia util da semana, e so uma vez por semana."""
    segunda_desta = hoje - timedelta(days=hoje.weekday())
    if hoje != primeiro_dia_util(segunda_desta):
        return False, 'nao e o primeiro dia util da semana'
    marca = _arq_marca(segunda_desta)
    if os.path.exists(marca):
        return False, f'ja rodou nesta semana ({os.path.basename(marca)})'
    return True, ''


def _pasta():
    return c.pasta_saida(None, 'INADIMPLENCIA_SEMANAL')


def _arq_marca(segunda):
    return os.path.join(_pasta(), f'_rodado_{segunda.isoformat()}.json')


def _arq_controle():
    return os.path.join(_pasta(), '_controle_cards.json')


def _ler_controle():
    try:
        with open(_arq_controle(), encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {'cards': {}, 'ultimo_domingo': None}


def _gravar_controle(ctrl):
    with open(_arq_controle(), 'w', encoding='utf-8') as f:
        json.dump(ctrl, f, ensure_ascii=False, indent=1)


def _data(v):
    return datetime.strptime(v, '%Y-%m-%d').date() if v else None


def janela_inicio(segunda, ctrl):
    """Primeiro dia de vencimento que conta como novo nesta rodada (cobre semana em que a rotina nao rodou)."""
    if not ctrl.get('ultimo_domingo'):
        return segunda
    return min(segunda, _data(ctrl['ultimo_domingo']) + timedelta(days=1))


def inadimplentes(transacoes, segunda, domingo, ctrl):
    """Cards com parcela em aberto: vencida na janela desta rodada, ou ja reportados antes (ate pagar)."""
    ini = janela_inicio(segunda, ctrl)
    ja = ctrl.get('cards', {})
    por_card = defaultdict(list)
    novo = defaultdict(bool)
    sem_card = []
    for t in transacoes:
        if t.get('entry_type') != 'income' or t.get('is_internal') or t.get('date_payment'):
            continue
        venc = _data(t.get('date_due'))
        if venc is None or venc > domingo:
            continue
        if not t.get('lawsuit_id'):
            if venc >= ini:
                sem_card.append(t)
            continue
        por_card[t['lawsuit_id']].append(t)
        if venc >= ini:
            novo[t['lawsuit_id']] = True
    cards = []
    for lid, lancs in por_card.items():
        if not (novo[lid] or lid in ja):
            continue
        cards.append({
            'lawsuit_id': lid,
            'nome': lancs[0].get('name') or '(sem nome)',
            'qtd': len(lancs),
            'total': round(sum(float(x.get('amount') or 0) for x in lancs), 2),
            'mais_antigo': min(x['date_due'] for x in lancs),
        })
    cards.sort(key=lambda x: (-x['total'], x['nome']))
    return cards, sem_card


def texto_da_tarefa(card, domingo):
    return (f"INADIMPLENCIA (ate {domingo.strftime('%d/%m/%Y')}): {c.moeda(card['total'])} em {card['qtd']} "
            f"parcela(s) em aberto, vencimento mais antigo {c.data_br(card['mais_antigo'])}. "
            f"Entrar em contato com o cliente para cobrar.")


def texto_sem_card(t):
    return (f"LANCAMENTO SEM PROCESSO: {t.get('name')}, {c.moeda(float(t.get('amount') or 0))}, "
            f"venc. {c.data_br(t.get('date_due'))}, em aberto. Vincular ao processo do cliente no ADVBOX ou cobrar.")


def destinatarios(hoje):
    """[(ids, data de inicio)]: Dr. Alvaro sempre; Rita entra no dia seguinte ao fim da viagem."""
    alvaro = equipe.CARGOS['TITULAR']['advbox_id']
    rita = equipe.CARGOS['RITA']['advbox_id']
    ini, fim = (date.fromisoformat(x) for x in equipe.VIAGEM_RITA)
    if ini <= hoje <= fim:
        return [([alvaro], hoje.isoformat()), ([rita], (fim + timedelta(days=1)).isoformat())]
    return [([alvaro, rita], hoje.isoformat())]


def texto_resumo(cards, sem_card, segunda, domingo):
    periodo = f"{segunda.strftime('%d/%m')} a {domingo.strftime('%d/%m/%Y')}"
    if not cards and not sem_card:
        return f"INADIMPLENTES DA SEMANA {periodo}\n\nNenhum cliente inadimplente nesta semana. Nada a cobrar."
    partes = [f"INADIMPLENTES DA SEMANA {periodo}", '']
    for x in cards:
        partes.append(f"- [card {x['lawsuit_id']}] {x['nome']}: {c.moeda(x['total'])} em {x['qtd']} parcela(s), "
                      f"venc. mais antigo {c.data_br(x['mais_antigo'])}")
    if cards:
        partes += ['', f"Total: {c.moeda(sum(x['total'] for x in cards))} de {len(cards)} card(s)."]
    if sem_card:
        partes += ['', 'SEM CARD (sem processo no ADVBOX; vira tarefa no processo interno da Rita):']
        partes += [f"- {t.get('name')}: {c.moeda(float(t.get('amount') or 0))}, venc. {c.data_br(t.get('date_due'))}"
                   for t in sem_card]
    return '\n'.join(partes)


def _transacoes_reais():
    from advbox_integration import listar_transacoes
    return listar_transacoes({'date_due_start': '2000-01-01'})


def _tarefas_criadas(cards, sem_card, domingo, hoje):
    from advbox_integration import buscar_tipo_tarefa, criar_publicacao
    tipo = buscar_tipo_tarefa(TIPO_TAREFA)
    if not tipo:
        print(f'PARADO: tipo de tarefa "{TIPO_TAREFA}" nao encontrado no ADVBOX. Nenhuma tarefa criada.')
        return None
    de = equipe.CARGOS['TITULAR']['advbox_id']
    feitas = []
    for card in cards:
        for ids, inicio in destinatarios(hoje):
            r = criar_publicacao(card['lawsuit_id'], tipo, ids, comments=texto_da_tarefa(card, domingo),
                                 from_id=de, start_date=inicio)
            feitas.append((card['lawsuit_id'], ids, inicio, bool(r and r.get('success'))))
    if sem_card:
        processo = equipe.PROCESSO_INTERNO_RITA
        if not processo:
            print(f'AVISO: {len(sem_card)} lancamento(s) sem card nao viraram tarefa: falta o ID do '
                  'processo interno da Rita (config/equipe.py, PROCESSO_INTERNO_RITA).')
        else:
            for t in sem_card:
                for ids, inicio in destinatarios(hoje):
                    r = criar_publicacao(processo, tipo, ids, comments=texto_sem_card(t),
                                         from_id=de, start_date=inicio)
                    feitas.append((f"interno:{t.get('id')}", ids, inicio, bool(r and r.get('success'))))
    return feitas


def executar(exemplo=False, saida=None, hoje=None, criar=False, agendado=False):
    hoje = hoje or date.today()
    if agendado:
        pode, motivo = deve_rodar_agora(hoje)
        if not pode:
            print(f'Nada a fazer hoje: {motivo}.')
            return None
    segunda, domingo = semana_anterior(hoje)
    c.cabecalho_execucao('INADIMPLENTES DA SEMANA ANTERIOR (ADVBOX - uma tarefa por card)', exemplo)

    ctrl = {'cards': {}, 'ultimo_domingo': None} if exemplo else _ler_controle()
    if exemplo:
        base = _exemplo(hoje)
        criar = False  # exemplo nunca cria tarefa e nao grava nada
    else:
        if not c.advbox_configurado():
            print('Modo seguro: sem ADVBOX_API_TOKEN no config/.env. Nada consultado.')
            return None
        print('Buscando lancamentos no ADVBOX...')
        base = _transacoes_reais()

    cards, sem_card = inadimplentes(base, segunda, domingo, ctrl)
    corpo = texto_resumo(cards, sem_card, segunda, domingo)
    print('\n' + corpo)

    arq = os.path.join(c.pasta_saida(saida, 'INADIMPLENCIA_SEMANAL'), f'inadimplentes_{domingo.isoformat()}.txt')
    with open(arq, 'w', encoding='utf-8') as f:
        f.write(corpo + '\n')
    print(f'\nTexto salvo em: {arq}')

    if not criar:
        if cards:
            print(f'\nPREVIA (nada criado): {len(cards)} card(s), tarefa para '
                  + ', '.join(f"{'/'.join(ids)} a partir de {ini}" for ids, ini in destinatarios(hoje)) + '.')
            print('Para criar de verdade: adicionar --criar-tarefas.')
        return cards

    if not cards and not sem_card:
        print('\nNenhum card com inadimplencia: nenhuma tarefa criada.')
    else:
        feitas = _tarefas_criadas(cards, sem_card, domingo, hoje)
        if feitas is None:
            return None
        print(f'\nTarefas criadas no ADVBOX: {sum(1 for f in feitas if f[3])}/{len(feitas)}.')
        for lid, ids, ini, sucesso in feitas:
            if not sucesso:
                print(f'  FALHOU: {lid} (destinatarios {ids}, inicio {ini})')
        ok = {f[0] for f in feitas if f[3]}
        for card in cards:
            if card['lawsuit_id'] in ok:
                ctrl['cards'].setdefault(card['lawsuit_id'], domingo.isoformat())
        if all(f[3] for f in feitas):
            ctrl['ultimo_domingo'] = domingo.isoformat()
        _gravar_controle(ctrl)

    marca = _arq_marca(hoje - timedelta(days=hoje.weekday()))
    with open(marca, 'w', encoding='utf-8') as f:
        json.dump({'rodado_em': datetime.now().isoformat(timespec='seconds'), 'cards': len(cards)}, f)
    return cards
