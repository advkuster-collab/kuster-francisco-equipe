"""
Onde a procuracao + CH e assinada. Mesma cara nas duas: enviar(), situacao(), baixar().

AssinaturaAutentique  cria o documento de verdade (AUTENTIQUE_SANDBOX=1 no .env = teste sem credito)
AssinaturaFicticia    simulacao: link falso; na simulacao, digitar /assinou marca como assinado
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402,F401

import autentique  # noqa: E402
from config.gestante import AUTENTIQUE  # noqa: E402

MENSAGEM = 'Procuração e contrato de honorários - Küster & Francisco Advocacia.'


class AssinaturaAutentique:
    def enviar(self, nome_documento, pdf, signataria, telefone):
        return autentique.criar_documento(
            nome_documento, pdf, signataria, telefone,
            pasta_id=os.getenv('AUTENTIQUE_PASTA_GESTANTE', '').strip(), mensagem=MENSAGEM,
            entrega_whatsapp=AUTENTIQUE['entrega'] == 'AUTENTIQUE_WHATSAPP')

    def situacao(self, doc_id):
        return autentique.situacao(doc_id)[0]

    def baixar(self, doc_id, destino):
        return autentique.baixar_assinado(doc_id, destino)


class AssinaturaFicticia:
    def __init__(self):
        self.assinados = set()

    def enviar(self, nome_documento, pdf, signataria, telefone):
        doc_id = f'ficticio-{telefone}'
        return {'id': doc_id, 'nome': nome_documento, 'link': 'https://assina.ae/EXEMPLO', 'sandbox': True}

    def situacao(self, doc_id):
        return 'ASSINADO' if doc_id in self.assinados else 'PENDENTE'

    def baixar(self, doc_id, destino):
        return ''
