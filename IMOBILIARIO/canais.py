"""
Por onde a IA fala. Todos tem a mesma cara: enviar(), digitando(), avisar_closer().

CanalWhatsApp  envia de verdade pelo numero do produto (GrapeCRM, canal IMOBILIARIO em config/whatsapp.py)
CanalSombra    recebe e responde so no log - para testar com lead real sem falar com ninguem
CanalTerminal  simulacao na tela (python IMOBILIARIO/main.py simular)
"""
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402,F401

import whatsapp as wa  # noqa: E402
from config.imobiliario import CLOSER  # noqa: E402

CONTA = 'IMOBILIARIO'
log = logging.getLogger('imobiliario')


class CanalWhatsApp:
    def enviar(self, telefone, texto):
        ok, resp = wa.enviar_texto(telefone, texto, conta=CONTA)
        if not ok:
            log.error('WhatsApp NAO enviado para %s: %s', telefone, resp)
        return ok

    def digitando(self, telefone):
        wa.digitando(telefone, conta=CONTA)

    def avisar_closer(self, texto):
        log.info('AVISO CLOSER: %s', texto.replace('\n', ' | '))
        if CLOSER.get('whatsapp'):
            ok, resp = wa.enviar_texto(CLOSER['whatsapp'], texto, conta=CONTA)
            if not ok:
                log.error('Aviso para a closer NAO enviado: %s', resp)


class CanalSombra:
    def enviar(self, telefone, texto):
        log.info('[SOMBRA] para %s: %s', telefone, texto.replace('\n', ' | '))
        return True

    def digitando(self, telefone):
        pass

    def avisar_closer(self, texto):
        log.info('[SOMBRA] aviso closer: %s', texto.replace('\n', ' | '))


class CanalTerminal:
    def enviar(self, telefone, texto):
        print(f'\n  IA > {texto}'.replace('\n', '\n       '))
        return True

    def digitando(self, telefone):
        pass

    def avisar_closer(self, texto):
        print(f"\n  [aviso para {CLOSER['nome']}]\n  " + texto.replace('\n', '\n  '))
