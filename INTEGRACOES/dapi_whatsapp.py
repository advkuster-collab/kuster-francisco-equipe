"""
WhatsApp pela D-API (api.d-api.cloud) - canal proprio do escritorio.

O escritorio contrata a propria instancia (cerca de R$ 90/mes) e coloca no config/.env:

    DAPI_SESSION=NOME-DA-SESSAO
    DAPI_TOKEN=...

Nada e enviado sem essas duas variaveis preenchidas: as funcoes devolvem
(False, {'erro': 'D-API nao configurada'}) e quem chamou avisa na tela.

Produto com numero proprio (ex.: quitacao de financiamento imobiliario) usa outra
instancia, escolhida pelo parametro conta='IMOBILIARIO':

    DAPI_IMOBILIARIO_SESSION=...
    DAPI_IMOBILIARIO_TOKEN=...

Uso:
    from dapi_whatsapp import enviar_texto, enviar_documento
    ok, resp = enviar_texto('47988068764', 'Bom dia!')

Teste rapido da linha:
    python INTEGRACOES/dapi_whatsapp.py status
    python INTEGRACOES/dapi_whatsapp.py teste 47988068764
"""
import base64
import os
import re
import sys

import requests

BASE = 'https://api.d-api.cloud/api/v1'
TIMEOUT = 30

MIME = {
    'pdf': 'application/pdf',
    'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'doc': 'application/msword',
    'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png',
    'mp4': 'video/mp4', 'ogg': 'audio/ogg',
}


# ------------------------------------------------------------------ credenciais

def _prefixo(conta=''):
    return f'DAPI_{conta.upper()}_' if conta else 'DAPI_'


def _cred(conta=''):
    p = _prefixo(conta)
    sessao = (os.getenv(p + 'SESSION') or '').strip()
    token = (os.getenv(p + 'TOKEN') or '').strip()
    if not sessao or not token or 'AQUI' in (sessao + token).upper():
        return '', ''
    return sessao, token


def configurada(conta=''):
    return all(_cred(conta))


def _sem_cred(conta=''):
    p = _prefixo(conta)
    return {'erro': f'D-API nao configurada ({p}SESSION/{p}TOKEN no config/.env)'}


# ------------------------------------------------------------------ destino

def destino(telefone):
    """Numero no formato da D-API: so digitos com DDI 55. Grupo vira ...@g.us."""
    t = str(telefone or '').strip()
    if not t:
        return ''
    if t.endswith('-group'):
        return t[:-len('-group')] + '@g.us'
    if '@' in t:
        if t.endswith(('@c.us', '@s.whatsapp.net')):
            return re.sub(r'\D', '', t.split('@')[0])
        return t
    d = re.sub(r'\D', '', t)
    if len(d) in (10, 11):          # DDD + numero, sem DDI
        d = '55' + d
    return d


# ------------------------------------------------------------------ http

def _post(caminho, corpo, timeout=TIMEOUT, conta='', com_sessao=True):
    sessao, token = _cred(conta)
    if not sessao:
        return False, _sem_cred(conta), 0
    if com_sessao:
        corpo = dict(corpo, sessionId=sessao)
    try:
        r = requests.post(f'{BASE}/{caminho}', json=corpo, timeout=timeout,
                          headers={'Authorization': token, 'Content-Type': 'application/json'})
    except requests.RequestException as e:
        return False, {'erro': f'{type(e).__name__}: {e}'}, 0
    try:
        j = r.json()
    except ValueError:
        j = {'raw': r.text[:500]}
    if not isinstance(j, dict):
        j = {'raw': j}
    ok = r.ok and j.get('success') is not False
    return ok, j, r.status_code


def _como_url(conteudo, nome='arquivo', ext=''):
    """Aceita URL, data: ou caminho de arquivo local (vira base64)."""
    s = str(conteudo or '')
    if s.startswith(('http://', 'https://', 'data:')):
        return s
    if os.path.exists(s):
        ext = (ext or s.rsplit('.', 1)[-1]).lower().lstrip('.')
        with open(s, 'rb') as f:
            dados = base64.b64encode(f.read()).decode()
        return f'data:{MIME.get(ext, "application/octet-stream")};base64,{dados}'
    raise ValueError(f'nao e URL nem arquivo existente: {nome}')


# ------------------------------------------------------------------ envio

def enviar_texto(telefone, texto, conta=''):
    if not str(texto or '').strip():
        return False, {'erro': 'texto vazio'}
    d = destino(telefone)
    if not d:
        return False, {'erro': 'telefone vazio ou invalido'}
    ok, j, st = _post('messages/send/text', {'to': d, 'text': str(texto)}, conta=conta)
    return (ok, j) if ok else (False, dict(j, http_status=st))


def digitando(telefone, segundos=4, conta=''):
    """Mostra 'digitando...' para o contato. Falha aqui nao importa: so devolve ok."""
    d = destino(telefone)
    if not d:
        return False
    ok, _, _ = _post('chats/presence', {'to': d, 'presence': 'typing', 'durationMs': int(segundos * 1000),
                                        'async': True}, timeout=10, conta=conta)
    return ok


def configurar_webhook(url, conta=''):
    """Aponta a sessao para a URL que recebe as mensagens (messages.received)."""
    sessao, _ = _cred(conta)
    if not sessao:
        return False, _sem_cred(conta)
    ok, j, st = _post(f'sessions/{sessao}/webhook', {'webhookUrl': url}, conta=conta, com_sessao=False)
    return (ok, j) if ok else (False, dict(j, http_status=st))


# ------------------------------------------------------------------ recebimento (webhook)

def ler_evento(evento):
    """
    Normaliza o webhook messages.received da D-API. Devolve None se nao for mensagem
    de contato para tratar (outro evento, grupo, status). Campos:
    telefone, nome, tipo, texto, media_url, id, de_mim, do_anuncio, sessao.
    """
    if not isinstance(evento, dict) or evento.get('event') != 'messages.received':
        return None
    d = evento.get('data') or {}
    if d.get('is_group'):
        return None
    de_mim = bool(d.get('fromMe'))
    # mensagem que a equipe mandou pelo celular: o contato e o destinatario
    contato = (d.get('to') if de_mim else d.get('from')) or {}
    jid = str(contato.get('jid') or '')
    if not jid or jid.endswith(('@g.us', '@broadcast', '@newsletter')):
        return None
    # [CONFERIR] nome exato do campo de lead de anuncio no context_info da D-API (so informativo)
    ctx = d.get('context_info') or {}
    return {
        'sessao': evento.get('sessionId') or '',
        'id': d.get('id') or '',
        'telefone': re.sub(r'\D', '', jid.split('@')[0]),
        'nome': d.get('from_name') or contato.get('name') or '',
        'tipo': d.get('type') or 'text',
        'texto': str(d.get('message') or ''),
        'media_url': d.get('media_url') or '',
        'de_mim': de_mim,
        'do_anuncio': bool(ctx.get('externalAdReply') or ctx.get('external_ad_reply') or ctx.get('ad')),
    }


def enviar_documento(telefone, documento, nome_arquivo='arquivo.pdf', legenda=''):
    d = destino(telefone)
    if not d:
        return False, {'erro': 'telefone vazio ou invalido'}
    ext = (nome_arquivo.rsplit('.', 1)[-1] if '.' in nome_arquivo else 'pdf').lower()
    try:
        url = _como_url(documento, nome_arquivo, ext)
    except ValueError as e:
        return False, {'erro': str(e)}
    ok, j, st = _post('messages/send/document', {
        'to': d, 'document': url, 'fileName': nome_arquivo,
        'mimetype': MIME.get(ext, 'application/octet-stream')})
    if not ok:
        return False, dict(j, http_status=st)
    if str(legenda or '').strip():
        enviar_texto(d, legenda)
    return ok, j


def enviar_imagem(telefone, imagem, legenda=''):
    d = destino(telefone)
    if not d:
        return False, {'erro': 'telefone vazio ou invalido'}
    try:
        url = _como_url(imagem, 'imagem', 'jpg')
    except ValueError as e:
        return False, {'erro': str(e)}
    ok, j, st = _post('messages/send/image', {'to': d, 'image': url, 'caption': legenda or ''})
    return (ok, j) if ok else (False, dict(j, http_status=st))


def status_sessao(conta=''):
    sessao, token = _cred(conta)
    if not sessao:
        return False, _sem_cred(conta)
    try:
        r = requests.get(f'{BASE}/sessions/{sessao}/status', timeout=20,
                         headers={'Authorization': token})
        return r.ok, (r.json() if r.content else {})
    except requests.RequestException as e:
        return False, {'erro': f'{type(e).__name__}: {e}'}
    except ValueError:
        return r.ok, {'raw': r.text[:300]}


if __name__ == '__main__':
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
    import ambiente  # noqa: F401  (carrega o .env)

    comando = sys.argv[1] if len(sys.argv) > 1 else 'status'
    if comando == 'status':
        print('D-API configurada:', configurada())
        print(status_sessao())
    elif comando == 'teste' and len(sys.argv) > 2:
        print(enviar_texto(sys.argv[2], 'Teste do sistema do escritorio. Se chegou, a linha esta no ar.'))
    else:
        print(__doc__)
