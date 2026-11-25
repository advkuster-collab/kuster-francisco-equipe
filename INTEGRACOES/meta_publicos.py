"""
Meta Marketing API - PUBLICOS PERSONALIZADOS (unica escrita permitida na Meta).

meta_ads_integration.py continua so leitura. Este modulo cria e atualiza publicos
(lista de clientes com hash e lookalike). Nao toca em campanha, conjunto, anuncio
nem orcamento. So e chamado com --enviar (COMERCIAL/main.py lista-quente).

Credenciais em config/.env (as mesmas do meta_ads_integration):
  META_ACCESS_TOKEN    precisa da permissao ads_management (ads_read nao basta para criar publico)
  META_AD_ACCOUNT_ID
A conta tambem precisa ter aceitado os Termos de Publico Personalizado
(Gerenciador de Anuncios > Publicos > criar publico de lista de clientes, uma vez).
"""
import json
import random

import requests

import meta_ads_integration as meta

ErroMeta = meta.ErroMeta
LOTE = 10000   # limite da Meta por chamada


def configurado():
    return meta.configurado()


def motivo():
    if not meta.get_token():
        return 'META_ACCESS_TOKEN vazio no config/.env'
    if not meta.conta_padrao():
        return 'META_AD_ACCOUNT_ID vazio no config/.env'
    return ''


def _post(caminho, dados):
    url = f'{meta._base()}/{caminho}'
    dados = dict(dados, access_token=meta.get_token())
    try:
        r = requests.post(url, data=dados, timeout=120)
    except requests.RequestException as e:
        raise ErroMeta(f'falha de rede na Meta API: {e}') from e
    try:
        j = r.json()
    except ValueError:
        j = {}
    if r.status_code != 200:
        erro = (j.get('error') or {})
        msg = erro.get('error_user_msg') or erro.get('message') or r.text[:300]
        raise ErroMeta(f'Meta API {r.status_code}: {msg}')
    return j


def criar_publico(nome, descricao=''):
    j = _post(f'{meta.conta_padrao()}/customaudiences', {
        'name': nome,
        'subtype': 'CUSTOM',
        'description': descricao,
        'customer_file_source': 'USER_PROVIDED_ONLY',
    })
    return j['id']


def substituir_membros(publico_id, schema, linhas):
    """Troca TODO o conteudo do publico pelas linhas (ja com hash). Quem saiu da lista sai do publico."""
    sessao = random.randint(1, 2 ** 62)
    lotes = [linhas[i:i + LOTE] for i in range(0, len(linhas), LOTE)] or [[]]
    for n, lote in enumerate(lotes, 1):
        _post(f'{publico_id}/usersreplace', {
            'session': json.dumps({'session_id': sessao, 'batch_seq': n,
                                   'last_batch_flag': n == len(lotes), 'estimated_num_total': len(linhas)}),
            'payload': json.dumps({'schema': schema, 'data': lote}),
        })


def criar_lookalike(nome, origem_id, pais='BR', proporcao=0.01):
    j = _post(f'{meta.conta_padrao()}/customaudiences', {
        'name': nome,
        'subtype': 'LOOKALIKE',
        'origin_audience_id': origem_id,
        'lookalike_spec': json.dumps({'country': pais, 'ratio': proporcao, 'type': 'similarity'}),
    })
    return j['id']
