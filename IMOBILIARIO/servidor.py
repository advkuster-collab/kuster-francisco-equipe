"""
Servidor que recebe o WhatsApp do produto (evento de mensagem do GrapeCRM) e
chama a IA de atendimento.

- Responde 200 na hora e processa depois (o remetente nao pode ficar esperando a IA).
- Espera o lead parar de digitar (IMOBILIARIO_ESPERA_SEGUNDOS, padrao 25) e responde
  tudo de uma vez: lead de anuncio manda 4 mensagens seguidas.
- Audio e transcrito (COMERCIAL/transcricao.py); o arquivo e apagado depois.
- Mensagem que a equipe manda pelo celular do numero do produto = a equipe assumiu:
  a IA para de responder aquele lead (volta com `main.py retomar`).
- A cada 5 min confere os lembretes de reuniao.

URL do webhook: https://SEU-SERVIDOR/webhook/<IMOBILIARIO_WEBHOOK_SEGREDO>
(o segredo no caminho protege contra evento falso).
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

import whatsapp as wa  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import atendente  # noqa: E402
import conversas  # noqa: E402
from canais import CONTA  # noqa: E402

ESPERA = int(os.getenv('IMOBILIARIO_ESPERA_SEGUNDOS') or 25)
log = logging.getLogger('imobiliario')


class Atendimento:
    """Junta as mensagens de cada lead e chama a IA quando ele para de digitar."""

    def __init__(self, agenda, canal):
        self.agenda, self.canal = agenda, canal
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
                    log.info('Equipe assumiu o lead %s pelo celular: IA pausada.', tel)
                conversas.salvar(lead)
                return
            conversas.registrar(lead, 'lead', _texto_da_mensagem(msg, lead))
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

    def _responder(self, tel):
        with self._mutex:
            self._timers.pop(tel, None)
        with self._trava(tel):
            lead = conversas.carregar(tel)
            try:
                r = atendente.atender(lead, self.agenda, self.canal)
                if r:
                    log.info('IA -> %s: %s | status %s', tel, r['acao'], lead.get('status'))
            except Exception as e:                      # o servidor nao pode cair por um lead
                log.exception('Falha ao atender %s: %s', tel, e)
                self.canal.avisar_closer(f'A IA falhou ao responder o lead {tel} ({type(e).__name__}). '
                                         'Responder manualmente pelo WhatsApp do produto.')

    def lembretes(self):
        for lead in atendente.lembretes_pendentes():
            with self._trava(lead['telefone']):
                atendente.enviar_lembrete(lead, self.canal)
                log.info('Lembrete enviado para %s', lead['telefone'])


def _texto_da_mensagem(msg, lead):
    if msg['tipo'] in ('text', 'edited_message', 'list_response', 'template_button_reply'):
        return msg['texto']
    if msg['tipo'] == 'audio':
        return '[áudio transcrito] ' + (_transcrever(msg['media_url']) or '(não deu para entender o áudio)')
    if msg['media_url']:
        lead.setdefault('anexos', []).append({'tipo': msg['tipo'], 'url': msg['media_url'],
                                              'quando': conversas.agora()})
    legenda = f": {msg['texto']}" if msg['texto'] else ''
    return f"[o lead enviou {msg['tipo']}{legenda}]"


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


def rodar(agenda, canal, porta, segredo, sessao_esperada=''):
    atend = Atendimento(agenda, canal)
    caminho = f'/webhook/{segredo}'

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
            if self.path != caminho:
                return self._fim(404)
            try:
                tamanho = int(self.headers.get('Content-Length') or 0)
                evento = json.loads(self.rfile.read(tamanho) or b'{}')
            except (ValueError, json.JSONDecodeError):
                return self._fim(400)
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
                log.exception('Falha nos lembretes: %s', e)
            threading.Event().wait(300)

    threading.Thread(target=relogio, daemon=True).start()
    servidor = ThreadingHTTPServer(('0.0.0.0', porta), Handler)
    log.info('Atendimento imobiliario no ar na porta %s (POST /webhook/<segredo>)', porta)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        log.info('Servidor parado.')


def sessao_do_produto():
    return wa.sessao(CONTA)
