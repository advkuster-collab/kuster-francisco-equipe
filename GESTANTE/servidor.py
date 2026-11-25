"""
Servidor do produto gestante.

  POST /webhook/<GESTANTE_WEBHOOK_SEGREDO>      mensagens do WhatsApp do produto (evento de mensagem do GrapeCRM)
  POST /autentique/<GESTANTE_WEBHOOK_SEGREDO>   eventos do Autentique (assinatura) - confere o HMAC
  GET  /saude                                   200 se esta no ar

- Responde 200 na hora e processa depois (o remetente nao pode ficar esperando a IA).
- Espera a lead parar de digitar (GESTANTE_ESPERA_SEGUNDOS, padrao 25) e responde tudo de uma vez.
- Audio e transcrito (COMERCIAL/transcricao.py); a gravacao e apagada depois.
- Foto/PDF vai para a pasta da cliente no Drive, ja identificado (GESTANTE/pasta.py).
- Mensagem que a equipe manda pelo celular do numero do produto = a equipe assumiu.
- A cada 10 min: assinaturas pendentes (mesmo sem webhook) e lembretes.
"""
import json
import logging
import os
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

import autentique  # noqa: E402
import whatsapp as wa  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atendente  # noqa: E402
import conversas  # noqa: E402
import pasta  # noqa: E402
from canais import CONTA  # noqa: E402

ESPERA = int(os.getenv('GESTANTE_ESPERA_SEGUNDOS') or 25)
TIPOS_DOCUMENTO = ('image', 'document', 'document_with_caption')
log = logging.getLogger('gestante')


class Atendimento:
    """Junta as mensagens de cada lead e chama a IA quando ela para de digitar."""

    def __init__(self, canal, assinatura, ativo):
        self.canal, self.assinatura, self.ativo = canal, assinatura, ativo
        self._timers, self._travas, self._mutex = {}, {}, threading.Lock()

    def _trava(self, tel):
        with self._mutex:
            return self._travas.setdefault(tel, threading.Lock())

    def receber(self, msg):
        tel = msg['telefone']
        with self._trava(tel):
            lead = conversas.carregar(tel, msg['nome'])
            if msg['id'] and msg['id'] in lead.get('ids_vistos', []):
                return                                   # evento repetido pelo Grape
            lead.setdefault('ids_vistos', []).append(msg['id'])
            lead['do_anuncio'] = lead.get('do_anuncio') or msg['do_anuncio']
            if msg['de_mim']:
                conversas.registrar(lead, 'equipe', msg['texto'] or f"[{msg['tipo']}]")
                if lead.get('modo') != 'HUMANO':
                    lead['modo'] = 'HUMANO'
                    log.info('Equipe assumiu a lead %s pelo celular: IA pausada.', tel)
                conversas.salvar(lead)
                return
            conversas.registrar(lead, 'lead', self._texto(msg))
            if msg['tipo'] in TIPOS_DOCUMENTO and msg['media_url']:
                if self.ativo:
                    r = pasta.guardar_anexo(lead, msg['media_url'], msg['tipo'], msg['texto'])
                    atendente.documento_recebido(lead, self.canal, r, self.ativo)
                else:
                    conversas.registrar(lead, 'sistema', 'Arquivo recebido (modo sombra: não baixado).')
            conversas.salvar(lead)
            modo = lead.get('modo')
        log.info('Lead %s (%s): %s', tel, msg['tipo'], (msg['texto'] or '')[:80])
        if modo == 'HUMANO':
            return
        with self._mutex:
            if tel in self._timers:
                self._timers[tel].cancel()
            t = threading.Timer(ESPERA, self._responder, args=(tel,))
            t.daemon = True
            self._timers[tel] = t
            t.start()

    def _texto(self, msg):
        if msg['tipo'] in ('text', 'edited_message', 'list_response', 'template_button_reply'):
            return msg['texto']
        if msg['tipo'] == 'audio':
            return '[áudio transcrito] ' + (_transcrever(msg['media_url']) or '(não deu para entender o áudio)')
        legenda = f": {msg['texto']}" if msg['texto'] else ''
        return f"[a lead enviou {msg['tipo']}{legenda}]"

    def _responder(self, tel):
        with self._mutex:
            self._timers.pop(tel, None)
        with self._trava(tel):
            lead = conversas.carregar(tel)
            try:
                r = atendente.atender(lead, self.canal, self.assinatura, ativo=self.ativo)
                if r:
                    log.info('IA -> %s: %s | status %s', tel, r['acao'], lead.get('status'))
            except Exception as e:                      # o servidor nao pode cair por uma lead
                log.exception('Falha ao atender %s: %s', tel, e)
                self.canal.avisar(f'A IA falhou ao responder a lead {tel} ({type(e).__name__}). '
                                  'Responder manualmente pelo WhatsApp do produto.')

    def evento_autentique(self, ev):
        if not ev or not ev['documento_id'] or ev['tipo'] not in ('signature.accepted', 'document.finished'):
            return
        lead = conversas.por_documento_autentique(ev['documento_id'])
        if not lead:
            log.info('Evento Autentique de documento fora do produto: %s', ev['documento_id'])
            return
        with self._trava(lead['telefone']):
            lead = conversas.carregar(lead['telefone'])
            if self.assinatura.situacao(ev['documento_id']) == 'ASSINADO':
                atendente.assinou(lead, self.canal, self.assinatura, self.ativo)
                conversas.salvar(lead)
                log.info('Procuração assinada: %s', lead['telefone'])

    def lembretes(self):
        for tel, o_que in atendente.lembretes(self.canal, self.assinatura, self.ativo):
            log.info('Rotina %s: %s', tel, o_que)


def _transcrever(url):
    if not url:
        return ''
    import requests
    sys.path.insert(0, os.path.join(ambiente.RAIZ, 'COMERCIAL'))
    caminho = ''
    try:
        import transcricao
        r = requests.get(url, timeout=60)
        r.raise_for_status()
        with tempfile.NamedTemporaryFile(suffix='.ogg', delete=False) as f:
            f.write(r.content)
            caminho = f.name
        return transcricao.transcrever(caminho).strip()
    except Exception as e:
        log.warning('Audio nao transcrito: %s', e)
        return ''
    finally:
        if caminho and os.path.exists(caminho):
            os.remove(caminho)                          # gravacao tem dado pessoal: nao guarda


def rodar(canal, assinatura, porta, segredo, ativo, sessao_esperada=''):
    atend = Atendimento(canal, assinatura, ativo)
    rota_wa, rota_aut = f'/webhook/{segredo}', f'/autentique/{segredo}'

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _fim(self, status, corpo=b'ok'):
            self.send_response(status)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(corpo)

        def do_GET(self):
            self._fim(200 if self.path == '/saude' else 404)

        def do_POST(self):
            if self.path not in (rota_wa, rota_aut):
                return self._fim(404)
            try:
                bruto = self.rfile.read(int(self.headers.get('Content-Length') or 0))
                evento = json.loads(bruto or b'{}')
            except (ValueError, json.JSONDecodeError):
                return self._fim(400)
            if self.path == rota_aut:
                if not autentique.webhook_valido(bruto, self.headers.get('X-Autentique-Signature')):
                    log.warning('Webhook do Autentique com assinatura invalida: ignorado.')
                    return self._fim(401)
                self._fim(200)
                threading.Thread(target=atend.evento_autentique, args=(autentique.ler_evento(evento),),
                                 daemon=True).start()
                return
            self._fim(200)
            wa.guardar_evento(evento)                    # [CONFERIR] formato do Grape: SAIDA/grape_eventos/
            msg = wa.ler_evento(evento)
            if msg and sessao_esperada and msg['sessao'] and msg['sessao'] != sessao_esperada:
                log.warning('Evento de outra conexao do Grape ignorado: %s', msg['sessao'])
                return
            if msg:
                threading.Thread(target=atend.receber, args=(msg,), daemon=True).start()

    def relogio():
        while True:
            try:
                atend.lembretes()
            except Exception as e:
                log.exception('Falha na rotina de lembretes: %s', e)
            threading.Event().wait(600)

    threading.Thread(target=relogio, daemon=True).start()
    servidor = ThreadingHTTPServer(('0.0.0.0', porta), Handler)
    log.info('Atendimento gestante no ar na porta %s (POST /webhook/<segredo> e /autentique/<segredo>)', porta)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        log.info('Servidor parado.')


def sessao_do_produto():
    return wa.sessao(CONTA)
