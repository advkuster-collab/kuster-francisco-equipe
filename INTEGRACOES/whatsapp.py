"""
WhatsApp do escritorio - pelo GrapeCRM (a D-API foi abandonada em 16/11/2026).

Mesmas funcoes que o modulo antigo da D-API tinha, para o resto do sistema so trocar o import:

    import whatsapp as wa
    ok, resp = wa.enviar_texto('47999999999', 'Bom dia!', conta='OPERACIONAL')

`conta` escolhe o numero (conexao do Grape) em config/whatsapp.py: COMERCIAL, OPERACIONAL,
IMOBILIARIO, GESTANTE. A mensagem cai no ticket do cliente no Grape (o CRM acha ou cria
o contato e o ticket pelo telefone).

ESTAS FUNCOES ENVIAM DE VERDADE. A trava (--enviar, revisao humana) fica em quem chama,
como sempre foi.

O que muda em relacao a D-API:
- arquivo so por URL publica (o Grape nao recebe arquivo local); procuracao/CH seguem por link
- "digitando..." nao existe no Grape: digitando() nao faz nada
- o webhook de entrada e configurado no painel do Grape, nao por aqui (configurar_webhook explica)
- ler_evento(): o formato do evento do Grape ainda nao foi visto ao vivo [CONFERIR]; cada evento
  recebido e guardado em SAIDA/grape_eventos/ (guardar_evento) para conferir o formato

Teste:
    python INTEGRACOES/whatsapp.py status
"""
import json
import os
import re
import sys
from datetime import datetime

import grape

_cache_conexoes = {}


# ------------------------------------------------------------------ canal -> conexao do Grape

def _nome_conexao(conta=''):
    from config.whatsapp import CONEXOES, PADRAO
    return CONEXOES.get((conta or PADRAO).upper(), '')


def conexao(conta=''):
    """A conexao do Grape do canal ({'id','name','phone_number','status'...}) ou None."""
    nome = _nome_conexao(conta)
    if not nome or '[PREENCHER]' in nome or not grape.configurado():
        return None
    if nome not in _cache_conexoes:
        try:
            achada = next((c for c in grape.conexoes()
                           if grape._norm(c.get('name')) == grape._norm(nome)), None)
        except RuntimeError:
            return None
        if not achada:
            return None
        _cache_conexoes[nome] = achada
    return _cache_conexoes[nome]


def sessao(conta=''):
    """Id da conexao do canal (o que a D-API chamava de sessao), ou ''."""
    c = conexao(conta)
    return c['id'] if c else ''


def configurada(conta=''):
    return bool(sessao(conta))


def motivo_nao_configurada(conta=''):
    nome = _nome_conexao(conta)
    if not grape.configurado():
        return 'GrapeCRM sem GRAPE_TOKEN no config/.env'
    if not nome or '[PREENCHER]' in nome:
        return f'numero do canal {conta or "padrao"}: config/whatsapp.py -> CONEXOES["{(conta or "").upper()}"]'
    return f'conexao "{nome}" nao existe no GrapeCRM (ver python INTEGRACOES/grape.py estrutura)'


# ------------------------------------------------------------------ destino

def destino(telefone):
    """Telefone so com digitos e DDI 55."""
    d = re.sub(r'\D', '', str(telefone or '').split('@')[0])
    if len(d) in (10, 11):
        d = '55' + d
    return d


# ------------------------------------------------------------------ envio

def _enviar(acao, conta):
    if not configurada(conta):
        return False, {'erro': motivo_nao_configurada(conta)}
    try:
        return True, acao(sessao(conta))
    except RuntimeError as e:
        return False, {'erro': str(e)}


def enviar_texto(telefone, texto, conta=''):
    if not str(texto or '').strip():
        return False, {'erro': 'texto vazio'}
    d = destino(telefone)
    if not d:
        return False, {'erro': 'telefone vazio ou invalido'}
    return _enviar(lambda s: grape.enviar_mensagem(str(texto), telefone=d, conexao_id=s, enviar=True), conta)


def enviar_texto_ticket(ticket_id, texto):
    """Responde dentro de um ticket que ja existe (sai pela conexao do proprio ticket)."""
    try:
        return True, grape.enviar_mensagem(str(texto), ticket_id=ticket_id, enviar=True)
    except RuntimeError as e:
        return False, {'erro': str(e)}


def _midia(telefone, url, tipo, legenda, nome, conta):
    if not str(url or '').startswith(('http://', 'https://')):
        return False, {'erro': 'o Grape so envia arquivo por URL publica (mandar o link, ex.: Autentique/Drive)'}
    d = destino(telefone)
    if not d:
        return False, {'erro': 'telefone vazio ou invalido'}
    return _enviar(lambda s: grape._acao('send_media', {
        'phone_number': d, 'session_id': s, 'media_url': url, 'media_type': tipo,
        'caption': legenda, 'filename': nome}, enviar=True), conta)


def enviar_documento(telefone, url, nome_arquivo='arquivo.pdf', legenda='', conta=''):
    return _midia(telefone, url, 'document', legenda, nome_arquivo, conta)


def enviar_imagem(telefone, url, legenda='', conta=''):
    return _midia(telefone, url, 'image', legenda, '', conta)


def digitando(telefone, segundos=4, conta=''):
    """O Grape nao tem 'digitando...'. Mantido para nao quebrar quem chama."""
    return True


def configurar_webhook(url, conta=''):
    """No Grape o webhook de entrada nao se configura por API: devolve o passo a passo."""
    nome = _nome_conexao(conta) or '?'
    return False, {'erro': (
        'no Grape isto e feito no painel. Em newcrm.grapemidia.com: Agentes de IA > n8n > novo agente, '
        f'com a URL {url}, e vincular a conexao "{nome}" a ele (Conexoes > {nome} > Tipo de integracao). '
        'Depois mande uma mensagem de teste para o numero e confira o evento em SAIDA/grape_eventos/.')}


def status_sessao(conta=''):
    c = conexao(conta)
    if not c:
        return False, {'erro': motivo_nao_configurada(conta)}
    return c.get('status') == 'connected', {k: c.get(k) for k in ('name', 'phone_number', 'status')}


# ------------------------------------------------------------------ recebimento (webhook)

def guardar_evento(evento):
    """Guarda o evento bruto em SAIDA/grape_eventos/ (nao versionado) para conferir o formato."""
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
        import ambiente
        pasta = ambiente.pasta_saida('grape_eventos')
        arq = os.path.join(pasta, datetime.now().strftime('%Y-%m-%d') + '.jsonl')
        with open(arq, 'a', encoding='utf-8') as f:
            f.write(json.dumps(evento, ensure_ascii=False) + '\n')
    except Exception:
        pass


def _primeiro(*valores):
    for v in valores:
        if v not in (None, '', {}, []):
            return v
    return ''


def ler_evento(evento):
    """
    Normaliza uma mensagem recebida do Grape. Devolve None se nao for mensagem de contato
    (outro evento, grupo, nota interna). Campos: telefone, nome, tipo, texto, media_url, id,
    de_mim, do_anuncio, sessao, ticket_id.

    [CONFERIR] escrito sem ter visto um evento real do Grape: aceita os nomes de campo que o
    proprio Grape usa na API (body, is_from_me, is_internal, media_url, phone_number, ticket_id)
    em varias posicoes. Conferir com SAIDA/grape_eventos/ assim que chegar o primeiro.
    """
    if not isinstance(evento, dict):
        return None
    nome_ev = str(_primeiro(evento.get('event'), evento.get('type'), evento.get('event_type'))).lower()
    if nome_ev and 'message' not in nome_ev and 'mensagem' not in nome_ev:
        return None
    d = evento.get('data') if isinstance(evento.get('data'), dict) else evento
    m = d.get('message') if isinstance(d.get('message'), dict) else d
    if m.get('is_internal') or d.get('is_group') or m.get('is_group'):
        return None
    contato = _primeiro(d.get('contact'), m.get('contact'), evento.get('contact')) or {}
    ticket = _primeiro(d.get('ticket'), evento.get('ticket')) or {}
    tel = _primeiro(contato.get('phone_number'), contato.get('phone'), d.get('phone_number'),
                    m.get('phone_number'), d.get('phone'), m.get('from'))
    tel = str(tel or '')
    if not tel or tel.endswith(('@g.us', '@broadcast', '@newsletter')):
        return None
    texto = str(_primeiro(m.get('body'), m.get('text'), m.get('message') if isinstance(m.get('message'), str) else '',
                          m.get('caption')) or '')
    media = str(_primeiro(m.get('media_url'), m.get('mediaUrl'), d.get('media_url')) or '')
    tipo = str(_primeiro(m.get('media_type'), m.get('message_type'), m.get('type') if m.get('type') != 'message' else '',
                         'text') or 'text')
    conexao_ev = _primeiro(d.get('connection'), evento.get('connection')) or {}
    return {
        'sessao': str(_primeiro(d.get('session_id'), d.get('connection_id'), m.get('session_id'),
                                conexao_ev.get('id') if isinstance(conexao_ev, dict) else '',
                                evento.get('session_id'), ticket.get('session_id')) or ''),
        'id': str(_primeiro(m.get('id'), d.get('message_id'), evento.get('id')) or ''),
        'telefone': destino(tel),
        'nome': str(_primeiro(contato.get('name'), d.get('contact_name'), m.get('contact_name')) or ''),
        'tipo': tipo,
        'texto': texto,
        'media_url': media,
        'de_mim': bool(_primeiro(m.get('is_from_me'), m.get('from_me'), m.get('fromMe'), False)),
        'do_anuncio': bool(_primeiro(contato.get('first_ad_referral'), d.get('ad_referral'), m.get('referral'), False)),
        'ticket_id': str(_primeiro(m.get('ticket_id'), ticket.get('id'), d.get('ticket_id')) or ''),
    }


if __name__ == '__main__':
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
    import ambiente  # noqa: F401  (carrega o .env)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    from config.whatsapp import CONEXOES
    for canal in CONEXOES:
        ok, info = status_sessao(canal)
        print(f"{canal:<12} {'OK ' if ok else '-- '} {info}")
