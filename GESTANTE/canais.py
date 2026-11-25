"""
Por onde a IA fala. Todos tem a mesma cara: enviar(), enviar_arquivo(), digitando(), avisar().

CanalWhatsApp  envia de verdade pelo numero do produto (GrapeCRM, canal GESTANTE em config/whatsapp.py)
CanalSombra    recebe e responde so no log - para testar com lead real sem falar com ninguem
CanalTerminal  simulacao na tela (python GESTANTE/main.py simular)

avisar(texto, para='equipe'|'inicial'): aviso interno (config/gestante.py -> AVISOS).
"""
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402,F401

import whatsapp as wa  # noqa: E402
from config.gestante import AVISOS  # noqa: E402

CONTA = 'GESTANTE'
log = logging.getLogger('gestante')


class CanalWhatsApp:
    def enviar(self, telefone, texto):
        ok, resp = wa.enviar_texto(telefone, texto, conta=CONTA)
        if not ok:
            log.error('WhatsApp NAO enviado para %s: %s', telefone, resp)
        return ok

    def digitando(self, telefone):
        wa.digitando(telefone, conta=CONTA)

    def avisar(self, texto, para='equipe'):
        log.info('AVISO %s: %s', para.upper(), texto.replace('\n', ' | '))
        numero = AVISOS.get(f'{para}_whatsapp') or AVISOS.get('equipe_whatsapp')
        if numero:
            ok, resp = wa.enviar_texto(numero, texto, conta=CONTA)
            if not ok:
                log.error('Aviso interno NAO enviado: %s', resp)


class CanalSombra:
    def enviar(self, telefone, texto):
        log.info('[SOMBRA] para %s: %s', telefone, texto.replace('\n', ' | '))
        return True

    def digitando(self, telefone):
        pass

    def avisar(self, texto, para='equipe'):
        log.info('[SOMBRA] aviso %s: %s', para, texto.replace('\n', ' | '))


class CanalTerminal:
    def enviar(self, telefone, texto):
        print(f'\n  IA > {texto}'.replace('\n', '\n       '))
        return True

    def digitando(self, telefone):
        pass

    def avisar(self, texto, para='equipe'):
        print(f'\n  [aviso interno -> {para}]\n  ' + texto.replace('\n', '\n  '))
