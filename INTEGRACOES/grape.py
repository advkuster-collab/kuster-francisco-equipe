"""
GrapeCRM (newcrm.grapemidia.com) - funil comercial, operacional e atendimento no WhatsApp.

Nao existe API documentada: e a mesma usada pelo node do n8n que a propria Grape publicou
(pacote npm `n8n-nodes-grape`). O n8n NAO e necessario - so o token gerado na tela dele.

No config/.env:

    GRAPE_URL=https://newapi.grapemidia.com
    GRAPE_TOKEN=...              Configuracoes > Integracoes > N8N > Gerar token
    GRAPE_WEBHOOK_SEGREDO=...    (opcional) segredo do Webhook Outbound, se for usado

Dois tipos de chamada:
    consultas  GET  /api/v1/n8n/query/...          header X-N8N-Auth: <token>   (so leitura)
    acoes      POST /api/v1/n8n/webhook/<token>    {"action": ..., "data": ...}

Regra do escritorio: consulta roda livre; TODA acao que grava no CRM ou manda mensagem ao
cliente so executa com enviar=True (na linha de comando, --enviar). Sem isso a funcao devolve
{'simulado': True, ...} dizendo o que faria. Apagar contato nao foi implementado de proposito.

Uso:
    from grape import tickets, coluna, mover_card
    col = coluna('FAZER INICIAL')
    for t in tickets(coluna_id=col['id']): ...
    mover_card(ticket_id, 'PROTOCOLAR', enviar=True)

Linha de comando:
    python INTEGRACOES/grape.py estrutura                     quadros, colunas, filas, usuarios, tags
    python INTEGRACOES/grape.py funil                         quantos tickets em cada coluna
    python INTEGRACOES/grape.py tickets "FAZER INICIAL"       tickets de uma coluna
    python INTEGRACOES/grape.py contato 47999999999           contato pelo telefone
    python INTEGRACOES/grape.py mensagens <ticket_id>         historico da conversa
    python INTEGRACOES/grape.py mover <ticket_id> "PROTOCOLAR" [--enviar]
    python INTEGRACOES/grape.py nota <ticket_id> "texto"      [--enviar]   (nota interna, cliente nao ve)
"""
import hashlib
import hmac
import json
import os
import re
import sys
import unicodedata

import requests

TIMEOUT = 30
PAGINA = 100


def _base():
    return (os.getenv('GRAPE_URL') or 'https://newapi.grapemidia.com').strip().rstrip('/')


def _token():
    t = (os.getenv('GRAPE_TOKEN') or '').strip()
    return '' if not t or 'AQUI' in t.upper() else t


def configurado():
    return bool(_token())


def _exigir_token():
    token = _token()
    if not token:
        raise RuntimeError('GrapeCRM nao configurado (GRAPE_TOKEN no config/.env)')
    return token


def _resposta(r):
    try:
        j = r.json()
    except ValueError:
        j = None
    if r.status_code == 401:
        raise RuntimeError('GrapeCRM: token invalido ou inativo (gerar outro em Integracoes > N8N)')
    if not r.ok:
        erro = (j or {}).get('error') if isinstance(j, dict) else None
        raise RuntimeError(f'GrapeCRM HTTP {r.status_code}: {erro or r.text[:300]}')
    return j


def _get(caminho, **params):
    token = _exigir_token()
    params = {k: v for k, v in params.items() if v not in (None, '')}
    try:
        r = requests.get(f'{_base()}/api/v1/n8n/query/{caminho}', headers={'X-N8N-Auth': token},
                         params=params, timeout=TIMEOUT)
    except requests.RequestException as e:
        raise RuntimeError(f'GrapeCRM fora do ar: {type(e).__name__}: {e}') from e
    return _resposta(r)


def _acao(action, data, enviar=False):
    """Executa uma acao no CRM. Sem enviar=True so devolve o que faria (modo sombra)."""
    data = {k: v for k, v in data.items() if v not in (None, '')}
    if not enviar:
        return {'simulado': True, 'action': action, 'data': data}
    token = _exigir_token()
    if action in MUDAM_O_CARD and data.get('ticket_id'):
        quem = equipe_atendendo(data['ticket_id'])
        if quem:
            _auditar(action, data, f'BLOQUEADO: {quem}')
            return {'bloqueado': True, 'motivo': quem, 'action': action, 'data': data}
    _auditar(action, data)
    try:
        r = requests.post(f'{_base()}/api/v1/n8n/webhook/{token}', json={'action': action, 'data': data},
                          timeout=TIMEOUT)
    except requests.RequestException as e:
        raise RuntimeError(f'GrapeCRM fora do ar: {type(e).__name__}: {e}') from e
    return _resposta(r)


_LEITURAS = {'get_ticket_info', 'find_contact', 'get_contact_info'}

# TRAVA (26/11/2026). A automacao mudando status/atribuicao/coluna de card que a equipe esta atendendo desfazia o
# aceite da atendente e o card voltava a Aguardando (vigia de 24/11; pre-atendimento no card do follow-up, 25/11).
# Toda acao abaixo passa por aqui: card com a equipe nas ultimas JANELA_EQUIPE_H horas -> nao executa.
MUDAM_O_CARD = {'update_ticket', 'assign_ticket', 'move_kanban', 'set_ticket_priority', 'set_ticket_queue',
                'close_ticket', 'reopen_ticket'}
JANELA_EQUIPE_H = 12
_ACEITE_HUMANO = re.compile(r'\[INFO\]\s*(?!Sistema\b)(.+?)\s+alterou o status de \w+ para Atendendo')
_ASSINADA = re.compile(r'^\*([^*\n]+?)\s*:\*')


def equipe_atendendo(ticket_id):
    """Nome de quem da equipe aceitou o card ou escreveu nele (mensagem assinada) nas ultimas JANELA_EQUIPE_H h;
    '' se ninguem. Os horarios do Grape vem em horario de Brasilia (marcados com Z). Sem conseguir ler a conversa,
    trava por seguranca."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    try:
        ms = _lista(_get(f'tickets/{ticket_id}/messages', limit=60))
    except RuntimeError as e:
        return f'nao deu para ler a conversa ({e})'
    limite = (datetime.now(ZoneInfo('America/Sao_Paulo')) - timedelta(hours=JANELA_EQUIPE_H)).strftime('%Y-%m-%dT%H:%M:%S')
    for m in sorted(ms, key=lambda m: m.get('created_at') or '', reverse=True):
        if (m.get('created_at') or '')[:19] < limite:
            break
        corpo = m.get('body') or ''
        achou = _ACEITE_HUMANO.search(corpo) or (m.get('is_from_me') and _ASSINADA.match(corpo))
        if achou:
            return f"{achou.group(1).strip()} em {m['created_at'][11:16]}"
    return ''


def _auditar(action, data, nota=''):
    """Registro de toda acao que grava no CRM (logs/grape_acoes.log): para cruzar com o que muda no Grape
    sem registro (ex.: card que volta sozinho para Aguardando, 25/11/2026). Falha aqui nunca trava o envio."""
    if action in _LEITURAS:
        return
    try:
        pasta = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'logs')
        os.makedirs(pasta, exist_ok=True)
        from datetime import datetime
        quem = os.path.basename(sys.argv[0]) + ' ' + ' '.join(sys.argv[1:3])
        alvo = data.get('ticket_id') or data.get('phone') or data.get('contact_id') or ''
        extra = {k: v for k, v in data.items() if k in ('status', 'user_id', 'column_id', 'kanban_column_id', 'tag_id')}
        with open(os.path.join(pasta, 'grape_acoes.log'), 'a', encoding='utf-8') as f:
            f.write(f"{datetime.now():%d/%m %H:%M:%S} {action} {alvo} {json.dumps(extra, ensure_ascii=False)} "
                    f"{nota + ' ' if nota else ''}[{quem}]\n")
    except Exception:
        pass


def _consulta_acao(action, data):
    """Acoes que so leem (buscar contato/ticket): rodam sem flag."""
    return _acao(action, data, enviar=True)


def _lista(j):
    if isinstance(j, list):
        return j
    if isinstance(j, dict):
        return j.get('data') or []
    return []


def _norm(texto):
    """Compara titulos ignorando emoji, acento, caixa e espacos: 'FAZER INICIAL 📑' == 'fazer inicial'."""
    t = unicodedata.normalize('NFKD', str(texto or ''))
    t = ''.join(c for c in t if c.isalnum() or c.isspace())
    return ' '.join(t.lower().split())


# ------------------------------------------------------------------ consultas (leitura)

def conexoes():
    return _lista(_get('connections'))


def filas():
    return _lista(_get('queues'))


def usuarios():
    return _lista(_get('users'))


def tags():
    return _lista(_get('tags'))


def quadros():
    return _lista(_get('kanban/boards'))


def colunas(quadro_id=''):
    return sorted(_lista(_get('kanban/columns', board_id=quadro_id)),
                  key=lambda c: (c.get('board_id') or '', c.get('position') or 0))


def coluna(titulo, quadro_id=''):
    """Coluna do Kanban pelo titulo (ignora emoji/acento/caixa). Erro se nao achar ou se for ambigua."""
    alvo = _norm(titulo)
    todas = colunas(quadro_id)
    achadas = [c for c in todas if _norm(c.get('title')) == alvo] or \
              [c for c in todas if alvo and alvo in _norm(c.get('title'))]
    if not achadas:
        raise RuntimeError(f'Coluna "{titulo}" nao existe no GrapeCRM')
    if len(achadas) > 1:
        nomes = ', '.join(c['title'].strip() for c in achadas)
        raise RuntimeError(f'Coluna "{titulo}" ambigua: {nomes}')
    return achadas[0]


def _por_nome(lista, nome, campo='name'):
    alvo = _norm(nome)
    for item in lista:
        if _norm(item.get(campo)) == alvo:
            return item
    raise RuntimeError(f'"{nome}" nao encontrado no GrapeCRM')


def usuario(nome):
    return _por_nome(usuarios(), nome)


def tag(nome):
    return _por_nome(tags(), nome)


def fila(nome):
    return _por_nome(filas(), nome)


def tickets(status='', prioridade='', usuario_id='', contato_id='', fila_id='', coluna_id='',
            ordenar='updated_at', ordem='desc', limite=None):
    """Tickets com filtros; pagina sozinho. limite=None traz todos."""
    saida, offset = [], 0
    while True:
        lote = PAGINA if limite is None else min(PAGINA, limite - len(saida))
        if lote <= 0:
            break
        j = _get('tickets', status=status, priority=prioridade, user_id=usuario_id, contact_id=contato_id,
                 queue_id=fila_id, kanban_column_id=coluna_id, sort_by=ordenar, sort_order=ordem,
                 limit=lote, offset=offset)
        dados = _lista(j)
        saida.extend(dados)
        if len(dados) < lote:
            break
        offset += len(dados)
    return saida


def mensagens(ticket_id, limite=50):
    return _lista(_get(f'tickets/{ticket_id}/messages', limit=limite))


def contatos(busca='', limite=50):
    return _lista(_get('contacts', search=busca, limit=limite))


def buscar_contato(telefone='', contato_id=''):
    if contato_id:
        return _consulta_acao('get_contact_info', {'contact_id': contato_id})
    return _consulta_acao('get_contact_info', {'phone_number': _telefone(telefone)})


def buscar_ticket(ticket_id):
    return _consulta_acao('get_ticket_info', {'ticket_id': ticket_id})


def _telefone(t):
    d = ''.join(c for c in str(t or '') if c.isdigit())
    return d if d.startswith('55') or not d else '55' + d


# ------------------------------------------------------------------ acoes no CRM (precisam de enviar=True)

def criar_contato(nome, telefone, email='', enviar=False):
    return _acao('create_contact', {'name': nome, 'phone_number': _telefone(telefone), 'email': email}, enviar)


def atualizar_contato(contato_id, nome='', email='', enviar=False):
    return _acao('update_contact', {'contact_id': contato_id, 'name': nome, 'email': email}, enviar)


def criar_ticket(contato_id, assunto='', prioridade='medium', enviar=False):
    return _acao('create_ticket', {'contact_id': contato_id, 'subject': assunto, 'priority': prioridade}, enviar)


def mover_card(ticket_id, coluna_titulo_ou_id, enviar=False):
    col = coluna_titulo_ou_id
    if not _parece_id(col):
        col = coluna(col)['id']
    return _acao('move_kanban', {'ticket_id': ticket_id, 'kanban_column_id': col}, enviar)


def nota_interna(ticket_id, texto, enviar=False):
    """Nota interna no ticket: a equipe ve, o cliente NAO recebe."""
    return _acao('send_internal_note', {'ticket_id': ticket_id, 'body': texto}, enviar)


def definir_notas(ticket_id, texto, enviar=False):
    return _acao('set_ticket_notes', {'ticket_id': ticket_id, 'notes': texto}, enviar)


def atribuir(ticket_id, usuario_nome_ou_id, enviar=False):
    u = usuario_nome_ou_id if _parece_id(usuario_nome_ou_id) else usuario(usuario_nome_ou_id)['id']
    return _acao('assign_ticket', {'ticket_id': ticket_id, 'user_id': u}, enviar)


def definir_fila(ticket_id, fila_nome_ou_id, enviar=False):
    f = fila_nome_ou_id if _parece_id(fila_nome_ou_id) else fila(fila_nome_ou_id)['id']
    return _acao('set_ticket_queue', {'ticket_id': ticket_id, 'queue_id': f}, enviar)


def definir_prioridade(ticket_id, prioridade, enviar=False):
    """prioridade: low, medium, high, urgent."""
    return _acao('set_ticket_priority', {'ticket_id': ticket_id, 'priority': prioridade}, enviar)


def marcar_tag(ticket_id, tag_nome_ou_id, enviar=False):
    t = tag_nome_ou_id if _parece_id(tag_nome_ou_id) else tag(tag_nome_ou_id)['id']
    return _acao('add_tag_to_ticket', {'ticket_id': ticket_id, 'tag_id': t}, enviar)


def tirar_tag(ticket_id, tag_nome_ou_id, enviar=False):
    t = tag_nome_ou_id if _parece_id(tag_nome_ou_id) else tag(tag_nome_ou_id)['id']
    return _acao('remove_tag_from_ticket', {'ticket_id': ticket_id, 'tag_id': t}, enviar)


def atualizar_ticket(ticket_id, status='', assunto='', enviar=False):
    """status: 'open' (Atendendo), 'pending' (Aguardando), 'closed'."""
    return _acao('update_ticket', {'ticket_id': ticket_id, 'status': status, 'subject': assunto}, enviar)


def fechar_ticket(ticket_id, enviar=False):
    return _acao('close_ticket', {'ticket_id': ticket_id}, enviar)


def reabrir_ticket(ticket_id, enviar=False):
    return _acao('reopen_ticket', {'ticket_id': ticket_id}, enviar)


# --- estas chegam ao CLIENTE no WhatsApp: so com --enviar e texto revisado

def enviar_mensagem(texto, ticket_id='', telefone='', nome='', conexao_id='', enviar=False):
    alvo = {'ticket_id': ticket_id} if ticket_id else \
        {'phone_number': _telefone(telefone), 'name': nome, 'session_id': conexao_id}
    return _acao('send_message', dict(alvo, body=texto), enviar)


def enviar_midia(url, tipo, ticket_id='', telefone='', legenda='', arquivo='', enviar=False):
    """tipo: image, video, audio, document. url precisa ser publica."""
    alvo = {'ticket_id': ticket_id} if ticket_id else {'phone_number': _telefone(telefone)}
    return _acao('send_media', dict(alvo, media_url=url, media_type=tipo, caption=legenda, filename=arquivo), enviar)


def agendar_followup(ticket_id, texto, minutos, contato_id='', enviar=False):
    return _acao('schedule_followup', {'ticket_id': ticket_id, 'contact_id': contato_id, 'message': texto,
                                       'delay_minutes': max(0, int(minutos))}, enviar)


def _parece_id(v):
    v = str(v or '')
    return len(v) == 36 and v.count('-') == 4


# ------------------------------------------------------------------ webhook outbound

def webhook_valido(corpo_bruto, assinatura):
    """Confere o header X-Webhook-Signature ('sha256=<hmac>') com GRAPE_WEBHOOK_SEGREDO."""
    segredo = (os.getenv('GRAPE_WEBHOOK_SEGREDO') or '').encode()
    if not segredo or not assinatura:
        return False
    recebido = str(assinatura).strip().lower()
    if recebido.startswith('sha256='):
        recebido = recebido[7:]
    esperado = hmac.new(segredo, corpo_bruto, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, recebido)


# ------------------------------------------------------------------ linha de comando

def _cli():
    args = [a for a in sys.argv[1:] if a != '--enviar']
    enviar = '--enviar' in sys.argv
    comando = args[0] if args else ''

    if comando == 'estrutura':
        nomes_quadro = {q['id']: q['name'] for q in quadros()}
        atual = None
        for c in colunas():
            if c['board_id'] != atual:
                atual = c['board_id']
                print(f"\n[{nomes_quadro.get(atual, atual)}]")
            print(f"  {c['position']:>2}. {c['title'].strip():<32} {c['id']}")
        print('\nFilas:    ' + ' | '.join(f['name'] for f in filas()))
        print('Usuarios: ' + ' | '.join(u['name'].strip() for u in usuarios()))
        print('Tags:     ' + ' | '.join(t['name'].strip() for t in tags()))
        print('Conexoes: ' + ' | '.join(f"{c['name']} ({c.get('status')})" for c in conexoes()))

    elif comando == 'funil':
        nomes_quadro = {q['id']: q['name'] for q in quadros()}
        cols = colunas()
        todos = tickets()
        print(f'{len(todos)} tickets no CRM')
        atual = None
        for c in cols:
            if c['board_id'] != atual:
                atual = c['board_id']
                print(f"\n[{nomes_quadro.get(atual, atual)}]")
            n = [t for t in todos if t.get('kanban_column_id') == c['id']]
            abertos = sum(1 for t in n if t.get('status') != 'closed')
            print(f"  {c['title'].strip():<32} {len(n):>4}   (abertos: {abertos})")
        sem = sum(1 for t in todos if not t.get('kanban_column_id'))
        print(f'\nSem coluna no Kanban: {sem}')

    elif comando == 'tickets' and len(args) > 1:
        col = coluna(args[1])
        lista = tickets(coluna_id=col['id'])
        print(f"{col['title'].strip()}: {len(lista)} tickets")
        for t in lista:
            print(f"  {t['id']}  {(t.get('contact_name') or '').strip()[:35]:<35} "
                  f"{t.get('status'):<8} {str(t.get('updated_at'))[:10]}")

    elif comando == 'contato' and len(args) > 1:
        print(json.dumps(buscar_contato(telefone=args[1]), ensure_ascii=False, indent=2))

    elif comando == 'mensagens' and len(args) > 1:
        for m in reversed(mensagens(args[1])):
            quem = 'NOTA INTERNA' if m.get('is_internal') else ('ESCRITORIO' if m.get('is_from_me') else 'CLIENTE')
            print(f"[{str(m.get('created_at'))[:16]}] {quem}: {m.get('body') or ''}")

    elif comando == 'mover' and len(args) > 2:
        print(json.dumps(mover_card(args[1], args[2], enviar=enviar), ensure_ascii=False, indent=2))

    elif comando == 'nota' and len(args) > 2:
        print(json.dumps(nota_interna(args[1], args[2], enviar=enviar), ensure_ascii=False, indent=2))

    else:
        print(__doc__)
        return
    if comando in ('mover', 'nota') and not enviar:
        print('\n(modo sombra: nada foi gravado no CRM. Repita com --enviar para executar.)')


if __name__ == '__main__':
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
    import ambiente  # noqa: F401  (carrega o .env)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    _cli()
