"""
Follow-up automatico - POP 004 FOLLOW-UP v5 + banco 004.1 (quarta excecao, Dr. Alvaro 16/11/2026).

LIGAR (1 dia) -> FLP 1 (2 dias, 6 contatos) -> FLP 2 (semana seguinte) -> FLP 3 (1a semana do mes
seguinte) -> FLP 4 (2 meses) -> Arquivado mensal (12 meses) -> Arquivado permanente (a cada 60 dias)
Sem caso / prazo vencido -> Relacionamento (a cada 6 meses). Em qualquer ponto: RESPONDEU -> para
tudo -> card em LIGAR, atribuido a vendedora, nota com o codigo que gerou a resposta (POP 004 regra 1).

Quem entra:
  - lead novo (chegou depois da 1a execucao) que passou o dia em LIGAR sem responder nada;
  - qualquer card que a vendedora mover para "Follow-up 1" (voltou e sumiu: proxima variacao, regra 6).
Os cards que ja estavam nas colunas na 1a execucao nao sao tocados.

Comandos (python COMERCIAL/main.py followup ...):
    pendencias | painel
    rodar [--enviar]          a VPS roda de 15 em 15 min. Sem --enviar: simulacao (registro separado)
    parar <ticket_id>         tira o lead do follow-up
"""
import json
import os
import re
import sys
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

from config import followup as C  # noqa: E402

DIR = os.path.join(ambiente.SAIDA, 'followup')
ATIVO, RESPONDEU, SAIU, PARADO, BASE = 'ATIVO', 'RESPONDEU', 'SAIU DO FLUXO', 'PARADO', 'JA ESTAVA NA COLUNA'
LETRAS = 'ABC'


def _arquivo(enviar):
    return os.path.join(DIR, 'registro.json' if enviar else 'registro_simulacao.json')


def _ler(enviar):
    try:
        with open(_arquivo(enviar), encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {'leads': {}}


def tickets_com_mensagem():
    """Cards ATIVOS no follow-up que ja receberam mensagem da IA (o vigia do pre-atendimento os mantem
    em Atendendo: o Grape devolve o ticket a Aguardando logo depois do envio)."""
    ids = set()
    for lead in _ler(True).get('leads', {}).values():
        if lead.get('status') != ATIVO:
            continue
        for a in lead.get('agenda') or []:
            usado = a.get('usado') or ''
            if usado and any(p and p not in C.LIGACOES for p in usado.split('+')):
                ids.add(lead['ticket_id'])
                break
    return ids


def tickets_conhecidos():
    """Todo card que ja passou pelo follow-up (inclusive o card antigo de quem foi unificado)."""
    ids = set()
    for k, lead in _ler(True).get('leads', {}).items():
        ids.update(x for x in (k, lead.get('ticket_id'), lead.get('ticket_original')) if x)
    return ids


def _gravar(reg, enviar):
    os.makedirs(DIR, exist_ok=True)
    tmp = _arquivo(enviar) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, _arquivo(enviar))


def _agora():
    return datetime.now().astimezone()


def _iso(dt):
    return dt.isoformat(timespec='seconds')


def _dt(s):
    if not s:
        return None
    # O Grape grava hora de Brasilia com sufixo "Z" (conferido em 16/11/2026): ler como hora local.
    from zoneinfo import ZoneInfo
    d = datetime.fromisoformat(str(s).rstrip('Z'))
    return d if d.tzinfo else d.replace(tzinfo=ZoneInfo('America/Sao_Paulo'))


# ------------------------------------------------------------------ calendario

def _feriados():
    extras = {x.strip() for x in (os.getenv('FERIADOS_EXTRAS') or '').split(',') if x.strip()}
    from config import reativacao as R
    return set(R.FERIADOS_FIXOS), extras


def dia_util(d):
    if C.DOMINGO_E_FERIADO:
        return True                            # Dr. Alvaro, 17/11/2026: manda todos os dias
    fixos, extras = _feriados()
    return d.weekday() != 6 and d.strftime('%d-%m') not in fixos and d.isoformat() not in extras \
        and d.strftime('%d/%m/%Y') not in extras


def _proximo_util(d):
    while not dia_util(d):
        d += timedelta(days=1)
    return d


def inicio_da_etapa(regra, base):
    """Primeiro dia da etapa, a partir de `base` (data do ultimo contato da etapa anterior)."""
    if regra == 'hoje':
        return base
    if regra == 'proximo_dia':
        return base + timedelta(days=1)
    if regra == 'proxima_segunda':
        return base + timedelta(days=7 - base.weekday())
    if regra == 'primeira_segunda_mes_seguinte':
        m = date(base.year + (base.month == 12), base.month % 12 + 1, 1)
        return m + timedelta(days=(7 - m.weekday()) % 7)
    if regra.startswith('mais_'):
        return base + timedelta(days=int(regra.split('_')[1]))
    raise ValueError(regra)


def montar_agenda(etapa, base):
    e = C.ETAPAS[etapa]
    ini = inicio_da_etapa(e['inicio'], base)
    agenda = []
    for dia, hora, codigo in e['contatos']:
        d = _proximo_util(ini + timedelta(days=dia))
        h, m = map(int, hora.split(':'))
        agenda.append({'quando': _iso(datetime(d.year, d.month, d.day, h, m).astimezone()), 'codigo': codigo, 'feito': ''})
    return agenda


# ------------------------------------------------------------------ textos

def _primeiro_nome(ticket):
    partes = re.sub(r'[^A-Za-zÀ-ÿ ]', ' ', ticket.get('contact_name') or '').split()
    return partes[0].capitalize() if partes and len(partes[0]) > 2 else 'Motorista'


def _valor(ticket):
    m = re.search(r'R\$\s*([\d.]+,\d{2})', (ticket.get('subject') or '').replace('\xa0', ' '))
    return m.group(1) if m else ''


def texto(codigo, lead, ticket, quando):
    """(codigo_usado, texto) com as variaveis trocadas, ou (codigo, '') se nenhuma variacao serve."""
    usado = codigo
    if codigo in C.RESERVAS and codigo not in C.MIDIAS:
        usado = C.RESERVAS[codigo]
    if usado == 'TX-03' and (lead.get('situacao') == 'TRABALHANDO'):
        usado = 'TX-03-TRABALHA'
    opcoes = C.TEXTOS.get(usado) or {}
    h1, h2 = C.HORARIOS_LIGACAO.get(quando.hour, ('13h', '16h'))
    variaveis = {'[NOME]': _primeiro_nome(ticket), '[SEU NOME]': C.SEU_NOME, '[VALOR]': _valor(ticket),
                 '[TEMPO]': lead.get('tempo') or '', '[HORÁRIO 1]': h1, '[HORÁRIO 2]': h2,
                 '[LINK DA SIMULAÇÃO]': C.LINK_SIMULACAO}
    letra = lead.get('tema') if usado in ('GT-01', 'GT-02', 'PS-01') else LETRAS[lead.get('ciclo', 0) % 3]
    ordem = [letra] + [x for x in LETRAS if x != letra]
    for v in ordem:
        t = opcoes.get(v)
        if not t:
            continue
        for chave, valor in variaveis.items():
            if chave in t:
                if not valor:
                    t = None
                    break
                t = t.replace(chave, valor)
        if t and '[' not in t:
            return f'{usado}-{v}', t
    if usado != 'PG-01':                       # nada serviu: pergunta de 1 palavra (reserva universal)
        return texto('PG-01', lead, ticket, quando)
    return usado, ''


# ------------------------------------------------------------------ CRM

def _colunas(grape_mod):
    todas = {grape_mod._norm(c['title']): c for c in grape_mod.colunas()}
    saida = {}
    for etapa, nomes in C.COLUNAS.items():
        for n in nomes:
            if grape_mod._norm(n) in todas:
                saida[etapa] = todas[grape_mod._norm(n)]
                break
    return saida


def _crm(enviar, acao, o_que):
    if not enviar:
        print(f'      (simulação) {o_que}')
        return None
    try:
        return acao()
    except RuntimeError as e:
        print(f'      ERRO no CRM ({o_que}): {e}')


def _situacao_do_pre(ticket_id):
    """Ficha do pre-atendimento (situacao, saida) se o lead passou por ele."""
    try:
        with open(os.path.join(ambiente.SAIDA, 'pre_atendimento', 'registro.json'), encoding='utf-8') as f:
            return (json.load(f)['leads'].get(ticket_id) or {}).get('ficha') or {}
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        return {}


def _entrar(reg, t, etapa, agora, motivo, grape_mod, cols, enviar, base=None):
    import pre_atendimento as pre
    if pre.eh_proprio_escritorio(t) or not pre.fila_permitida(t, grape_mod):
        reg['leads'][t['id']] = {'ticket_id': t['id'], 'nome': t.get('contact_name'), 'status': PARADO,
                                 'motivo': 'contato do escritório ou fora da fila Comercial (IA só no COMERCIAL)'}
        return None
    if etapa == 'FLP1' and motivo.startswith('1 dia em LIGAR') and not pre.eh_lead_da_campanha(t, grape_mod):
        reg['leads'][t['id']] = {'ticket_id': t['id'], 'nome': t.get('contact_name'), 'status': PARADO,
                                 'motivo': 'card em LIGAR sem simulação da campanha (não é lead do anúncio)'}
        return None
    if pre.eh_escritorio_advocacia(t):
        reg['leads'][t['id']] = {'ticket_id': t['id'], 'nome': t.get('contact_name'), 'status': PARADO,
                                 'motivo': 'escritório de advocacia -> Perdidos'}
        pre.mandar_para_perdido(t['id'], (t.get('contact_name') or '').strip(), grape_mod, enviar)
        return None
    antigo = reg['leads'].get(t['id']) or {}
    ciclo = antigo.get('ciclo', -1) + 1 if antigo and antigo.get('status') != BASE else 0
    ficha = _situacao_do_pre(t['id'])
    lead = {'ticket_id': t['id'], 'contact_id': t.get('contact_id'), 'nome': (t.get('contact_name') or '').strip(),
            'etapa': etapa, 'ciclo': ciclo, 'tema': LETRAS[ciclo % 3], 'status': ATIVO, 'entrou_em': _iso(agora),
            'motivo': motivo, 'situacao': ficha.get('situacao', ''), 'saida': ficha.get('saida_mes_ano', ''),
            'historico': antigo.get('historico', [])}
    meses = _meses_desde(lead['saida'])
    if meses is not None and meses > C.PRAZO_ANOS * 12:
        etapa = lead['etapa'] = 'RELACIONAMENTO'          # regra 5: prazo vencido -> Relacionamento
        lead['motivo'] += f' | saiu há {meses} meses: Relacionamento'
    lead['agenda'] = montar_agenda(etapa, base or agora.date())
    reg['leads'][t['id']] = lead
    col = cols.get(etapa)
    if col and t.get('kanban_column_id') != col['id']:
        _crm(enviar, lambda: grape_mod.mover_card(t['id'], col['id'], enviar=True), f"mover para {col['title'].strip()}")
        if enviar:
            t['kanban_column_id'] = col['id']      # senao, na mesma rodada, parece que a equipe tirou o card
    urgente = meses is not None and (C.PRAZO_ANOS * 12 - meses) <= C.MESES_URGENTE
    nota = (f"FOLLOW-UP automático: entrou em {etapa} ({motivo}). Variação {lead['tema']}."
            + (' URGENTE - DRA. BRUNA: prazo de 2 anos perto do fim.' if urgente else ''))
    _crm(enviar, lambda: grape_mod.nota_interna(t['id'], nota, enviar=True), 'nota: ' + nota)
    print(f"   + {lead['nome'][:30]} -> {etapa} ({motivo})")
    return lead


def _meses_desde(saida):
    try:
        d = datetime.strptime(saida or '', '%Y-%m').date()
    except ValueError:
        return None
    h = date.today()
    return (h.year - d.year) * 12 + h.month - d.month


# ------------------------------------------------------------------ uma passada

def rodar(enviar=False):
    import grape
    import whatsapp as wa
    if enviar:
        travas, _ = pendencias(silencioso=True)
        if travas:
            print('Travado (rode `followup pendencias`): ' + '; '.join(travas))
            return
    reg = _ler(enviar)
    agora = _agora()
    cols = _colunas(grape)
    ids_fluxo = {c['id']: e for e, c in cols.items()}
    tickets = {t['id']: t for t in grape.tickets()}
    if not reg.get('inicio'):
        reg['inicio'] = _iso(agora)
        for t in tickets.values():
            if t.get('kanban_column_id') in ids_fluxo and ids_fluxo[t['kanban_column_id']] != 'LIGAR':
                reg['leads'][t['id']] = {'ticket_id': t['id'], 'status': BASE, 'nome': t.get('contact_name')}
        print(f"Primeira execução: {len(reg['leads'])} card(s) que já estavam nas colunas de follow-up ficam de fora.")
    inicio = _dt(reg['inicio'])
    hoje0 = agora.replace(hour=0, minute=0, second=0, microsecond=0)

    # 1. entradas
    for t in tickets.values():
        lead = reg['leads'].get(t['id'])
        col_etapa = ids_fluxo.get(t.get('kanban_column_id'))
        criado = _dt(t.get('created_at'))
        if C.PUXAR_DE_LIGAR and col_etapa == 'LIGAR' and not lead and criado and criado > inicio and criado < hoje0 \
                and not t.get('last_customer_message_at'):
            _entrar(reg, t, 'FLP1', agora, '1 dia em LIGAR sem responder (POP 004)', grape, cols, enviar)
        elif col_etapa == 'FLP1' and (not lead or lead['status'] in (RESPONDEU, SAIU, PARADO)):
            if lead and lead['status'] == BASE:
                continue
            _entrar(reg, t, 'FLP1', agora, 'movido para Follow-up 1 pela equipe', grape, cols, enviar)

    # 2. leads no fluxo
    janela = dia_util(agora.date()) and C.HORA_INICIO <= agora.strftime('%H:%M') < C.HORA_FIM
    for lead in [l for l in reg['leads'].values() if l.get('status') == ATIVO]:
        t = tickets.get(lead['ticket_id'])
        if not t:
            continue
        esperado = {c['id'] for e, c in cols.items() if e == lead['etapa']}
        if enviar and esperado and t.get('kanban_column_id') not in esperado:
            lead['status'] = SAIU
            print(f"   {lead['nome'][:30]}: card movido pela equipe -> sai do follow-up.")
            if ids_fluxo.get(t.get('kanban_column_id')) != 'LIGAR':
                _etiqueta(t, '', enviar, grape)        # em LIGAR quem cuida da etiqueta e o pre-atendimento
            continue
        resp = _dt(t.get('last_customer_message_at'))
        if resp and resp > _dt(lead['entrou_em']):
            ultimo = next((a for a in reversed(lead['agenda']) if a['feito']), None)
            cod = (ultimo or {}).get('usado') or '-'
            lead['status'] = RESPONDEU
            lead['historico'].append({'quando': _iso(agora), 'respondeu_a': cod})
            print(f"   {lead['nome'][:30]}: RESPONDEU (ao {cod}) -> LIGAR.")
            if 'LIGAR' in cols:
                _crm(enviar, lambda: grape.mover_card(t['id'], cols['LIGAR']['id'], enviar=True), 'mover para LIGAR')
            _crm(enviar, lambda: grape.atribuir(t['id'], C.VENDEDORA, enviar=True), f'atribuir a {C.VENDEDORA}')
            _crm(enviar, lambda: grape.nota_interna(
                t['id'], f'FOLLOW-UP: o lead respondeu (código {cod}). Fluxo parado. Ligar hoje (POP 004 regra 1).',
                enviar=True), 'nota: respondeu')
            _etiqueta(t, '', enviar, grape)
            continue
        if _tem_tag(t, P.TAG_PAUSAR):
            continue                                   # equipe pausou pelo card: nada sai enquanto a etiqueta estiver
        import pre_atendimento as pre
        if not pre.fila_permitida(t, grape) or pre.eh_proprio_escritorio(t):
            continue                                   # IA so no numero COMERCIAL (Dr. Alvaro, 17/11/2026)
        _etiqueta(t, 'ATIVA', enviar, grape)
        # datas especiais (sem venda)
        dt_cod = C.DATAS_ESPECIAIS.get(agora.strftime('%d-%m'))
        if dt_cod and lead['etapa'] in C.ETAPAS_DATAS_ESPECIAIS and janela and agora.hour >= 9 \
                and lead.get('data_especial') != f'{agora.year}-{dt_cod}':
            _enviar_codigo(lead, t, dt_cod, agora, enviar, grape, wa)
            lead['data_especial'] = f'{agora.year}-{dt_cod}'
            _card_unificado(reg, lead, t)
            continue
        # proximo contato da agenda
        for a in lead['agenda']:
            if a['feito']:
                continue
            quando = _dt(a['quando'])
            if quando.date() < agora.date():
                a['feito'], a['usado'] = 'PULADO (dia passou)', ''
                continue
            if quando <= agora and janela:
                usado = _executar(lead, t, a['codigo'], agora, enviar, grape, wa)
                if usado is None:                  # WhatsApp fora do ar etc.: tenta a cada rodada (15 min)
                    a['falhas'] = a.get('falhas', 0) + 1
                    if a['falhas'] >= 8:           # 2 horas sem conseguir: desiste deste contato
                        a['feito'], a['usado'] = 'FALHOU (não enviou em 8 tentativas)', ''
                    break
                a['usado'] = usado
                a['feito'] = _iso(agora)
            break
        if all(a['feito'] for a in lead['agenda']):
            ultimo = max(_dt(a['quando']) for a in lead['agenda'])
            if agora.date() > ultimo.date():
                prox = C.ETAPAS[lead['etapa']]['proxima']
                if prox == lead['etapa']:
                    lead['ciclo'] += 1                         # rodizio recomeça com a proxima variacao
                lead['etapa'], lead['agenda'] = prox, montar_agenda(prox, ultimo.date())
                col = cols.get(prox)
                if col and t.get('kanban_column_id') != col['id']:
                    _crm(enviar, lambda: grape.mover_card(t['id'], col['id'], enviar=True), f"mover para {col['title'].strip()}")
                print(f"   {lead['nome'][:30]}: -> {prox}")
        _card_unificado(reg, lead, t)
        _gravar(reg, enviar)
    _gravar(reg, enviar)


def _card_unificado(reg, lead, t):
    """Mandou pelo numero sem o 9 (ver _enviar_codigo): o lead segue no card desse numero."""
    if lead['ticket_id'] != t['id']:
        reg['leads'][lead['ticket_id']] = lead
        reg['leads'][t['id']] = {'ticket_id': t['id'], 'nome': lead['nome'], 'status': SAIU,
                                 'motivo': f"card unificado no {lead['ticket_id']}"}


from config import pre_atendimento as P  # noqa: E402  (nomes das etiquetas IA ATIVA / IA PAUSADA)


def _tem_tag(t, nome):
    import grape
    return grape._norm(nome) in {grape._norm(x) for x in (t.get('tags') or [])}


def _etiqueta(t, quer, enviar, grape_mod):
    """Deixa no card IA ATIVA (quer='ATIVA') ou nenhuma (''). Nao mexe em IA PAUSADA (essa e da equipe).
    Etiqueta ainda nao criada no Grape: nao faz nada."""
    global _ID_ATIVA
    if not enviar:
        return
    if _ID_ATIVA is None:
        try:
            _ID_ATIVA = grape_mod.tag(P.TAG_ATENDER)['id']
        except RuntimeError:
            _ID_ATIVA = ''
    if not _ID_ATIVA:
        return
    tem = _tem_tag(t, P.TAG_ATENDER)
    try:
        if quer == 'ATIVA' and not tem:
            grape_mod.marcar_tag(t['id'], _ID_ATIVA, enviar=True)
            t.setdefault('tags', []).append(P.TAG_ATENDER)
        elif quer != 'ATIVA' and tem:
            grape_mod.tirar_tag(t['id'], _ID_ATIVA, enviar=True)
    except RuntimeError as e:
        print(f"      ERRO na etiqueta: {e}")


_ID_ATIVA = None


def _executar(lead, t, codigo, agora, enviar, grape_mod, wa):
    usados = []
    for parte in codigo.split('+'):
        if parte in C.LIGACOES:
            nota = f"TAREFA {C.SEU_NOME}: {parte} hoje às {agora:%Hh%M}. {C.LIGACOES[parte]}"
            _crm(enviar, lambda: grape_mod.nota_interna(t['id'], nota, enviar=True), 'nota: ' + nota)
            _crm(enviar, lambda: grape_mod.atribuir(t['id'], C.VENDEDORA, enviar=True), f'atribuir a {C.VENDEDORA}')
            usados.append(parte)
        else:
            u = _enviar_codigo(lead, t, parte, agora, enviar, grape_mod, wa)
            if u is None and len(codigo.split('+')) == 1:
                return None                        # so mensagem e nao saiu: a rodada seguinte tenta de novo
            usados.append(u)
    return '+'.join(u for u in usados if u)


def _enviar_codigo(lead, t, codigo, agora, enviar, grape_mod, wa):
    usado, msg = texto(codigo, lead, t, agora)
    if not msg:
        print(f"   {lead['nome'][:30]}: {codigo} sem texto possível - pulado.")
        return ''
    import pre_atendimento
    nome = pre_atendimento.cita_equipe(msg, f"{lead.get('nome') or ''} {t.get('contact_name') or ''}")
    if nome:                                   # regra do Dr. Alvaro: lead nao ve nome da equipe
        print(f"   {lead['nome'][:30]}: {codigo} BLOQUEADO (cita {nome}) - pulado.")
        return ''
    print(f"   {lead['nome'][:30]}: {usado} -> {msg[:90]}")
    if enviar:
        ok, resp = wa.enviar_texto_ticket(t['id'], msg)
        if not ok and 'no LID found' in str(resp.get('erro')):
            alt = pre_atendimento.numero_alternativo(t.get('contact_phone'))
            if alt:                                 # conta antiga sem o 9 (ver pre_atendimento.numero_alternativo)
                ok, resp = wa.enviar_texto(alt, msg, conta='COMERCIAL')
                if ok:
                    print(f"      enviado pelo número sem o 9 ({alt})")
                    res = (resp or {}).get('result') or {}
                    novo = res.get('ticket_id')
                    if novo and novo != t['id']:     # Dr. Alvaro (18/11/2026): um card so por lead
                        pre_atendimento.unificar_cards(t['id'], novo, grape_mod, alt, t.get('contact_phone'),
                                                       lead.get('nome'), res.get('contact_id', ''), abrir=False)
                        lead['ticket_original'], lead['ticket_id'] = t['id'], novo
                        print(f"      um card só: o do formulário foi finalizado, segue no {novo[:8]}")
        if not ok:
            print(f"      NÃO enviado: {resp.get('erro')}")
            return None                            # falha de envio: tenta de novo na proxima rodada
        _crm(enviar, lambda: grape_mod.nota_interna(lead['ticket_id'], f'{usado} enviado (follow-up {lead["etapa"]})',
                                                    enviar=True), 'nota do código')
        # Dr. Alvaro (24/11/2026): a IA mandou mensagem -> Atendendo (a coluna continua a do follow-up)
        _crm(enviar, lambda: grape_mod.atualizar_ticket(lead['ticket_id'], status='open', enviar=True), 'Atendendo')
    return usado


# ------------------------------------------------------------------ pendencias e painel

def pendencias(silencioso=False):
    import grape
    import whatsapp as wa
    travas, avisos = [], []
    from config import pre_atendimento as CP
    if getattr(CP, 'SO_RESPONDE_QUEM_ESCREVEU', True):
        travas.append('Follow-up automático proibido desde 11/12/2026 (Dr. Álvaro, 3 suspensões do número): '
                      'config/pre_atendimento.py -> SO_RESPONDE_QUEM_ESCREVEU')
    if not C.TEXTOS_CONFIRMADOS:
        travas.append('Textos do banco: config/followup.py -> TEXTOS_CONFIRMADOS')
    if not grape.configurado():
        travas.append('GRAPE_TOKEN no config/.env')
    else:
        cols = _colunas(grape)
        for etapa in ('LIGAR', 'FLP1', 'FLP2', 'FLP3'):
            if etapa not in cols:
                travas.append(f'Coluna da etapa {etapa} não existe no Grape: {C.COLUNAS[etapa]}')
        for etapa, nomes in C.COLUNAS.items():
            if etapa in cols and grape._norm(cols[etapa]['title']) != grape._norm(nomes[0]):
                avisos.append(f'Coluna "{nomes[0]}" não existe: {etapa} usa "{cols[etapa]["title"].strip()}"')
        try:
            grape.usuario(C.VENDEDORA)
        except RuntimeError:
            travas.append(f'Vendedora "{C.VENDEDORA}" não existe no Grape')
        if not wa.configurada('COMERCIAL'):
            travas.append('WhatsApp do Comercial: ' + wa.motivo_nao_configurada('COMERCIAL'))
    sem_midia = sorted(c for c in C.RESERVAS if c not in C.MIDIAS)
    avisos.append(f"Sem link de mídia, saem os textos reserva: {', '.join(sem_midia)}")
    if not silencioso:
        for t in travas:
            print(f'  [TRAVA] {t}')
        for a in avisos:
            print(f'  [aviso] {a}')
        print('\nPronto para --enviar.' if not travas else '\nSó simulação até resolver as travas.')
    return travas, avisos


def painel(enviar=True):
    reg = _ler(enviar)
    ativos = [l for l in reg['leads'].values() if l.get('status') == ATIVO]
    print(f"Follow-up: {len(ativos)} ativo(s); {sum(1 for l in reg['leads'].values() if l.get('status') == RESPONDEU)} "
          f"respondeu(ram).")
    for l in sorted(ativos, key=lambda x: x['etapa']):
        prox = next((a for a in l['agenda'] if not a['feito']), None)
        print(f"   {l['etapa']:<15} {l['nome'][:30]:<30} próximo: "
              f"{(_dt(prox['quando']).strftime('%d/%m %H:%M') + ' ' + prox['codigo']) if prox else '-'}")


def agendar(ticket_id, etapa, dias, enviar=False):
    """Poe um lead no follow-up numa etapa escolhida, com o 1o contato daqui a `dias` dias
    (ex.: lead que pediu contato so daqui a 3 meses)."""
    import grape
    if etapa not in C.ETAPAS:
        raise SystemExit(f"Etapa inválida. Use: {', '.join(C.ETAPAS)}")
    reg = _ler(enviar)
    reg.setdefault('inicio', _iso(_agora()))
    t = next((x for x in grape.tickets() if x['id'] == ticket_id), None)
    if not t:
        raise SystemExit('Ticket não encontrado no Grape.')
    cols = _colunas(grape)
    regra = C.ETAPAS[etapa]['inicio']
    # base tal que o 1o contato caia em hoje + dias, qualquer que seja a regra de inicio da etapa
    base = date.today() + timedelta(days=dias)
    if regra.startswith('mais_'):
        base -= timedelta(days=int(regra.split('_')[1]))
    elif regra == 'proximo_dia':
        base -= timedelta(days=1)
    lead = _entrar(reg, t, etapa, _agora(), f'agendado pela equipe para daqui a {dias} dias', grape, cols, enviar,
                   base=base)
    _gravar(reg, enviar)
    if lead:
        prox = lead['agenda'][0]
        print(f"   1º contato: {_dt(prox['quando']):%d/%m/%Y %H:%M} ({prox['codigo']})")


def parar(ticket_id):
    reg = _ler(True)
    if ticket_id not in reg['leads']:
        raise SystemExit('Ticket não está no follow-up.')
    reg['leads'][ticket_id]['status'] = PARADO
    _gravar(reg, True)
    print('Parado.')
