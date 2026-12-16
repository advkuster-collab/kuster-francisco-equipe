"""
Autentique - assinatura eletronica (API GraphQL v2, https://docs.autentique.com.br/api).

No config/.env:

    AUTENTIQUE_TOKEN=...              painel.autentique.com.br/perfil/api (conta principal)
    AUTENTIQUE_TOKEN_KF=...           segunda conta: usada quando a principal fica sem saldo no mes
    AUTENTIQUE_SANDBOX=1              documentos de teste (nao consomem credito); 0 em producao
    AUTENTIQUE_WEBHOOK_SEGREDO=...    segredo do webhook cadastrado no painel de desenvolvedor
    AUTENTIQUE_PASTA_GESTANTE=...     id da pasta "PROC - GESTANTES" (ver `pastas` abaixo)

Sem AUTENTIQUE_TOKEN nada e criado: as funcoes levantam RuntimeError e quem chamou avisa.

Uso:
    from autentique import criar_documento, buscar_documento
    doc = criar_documento('PROCURAÇÃO MARIA DA SILVA', 'proc.pdf', 'MARIA DA SILVA', '5547999999999')
    doc['link']    -> link curto de assinatura da cliente

Teste rapido:
    python INTEGRACOES/autentique.py pastas
    python INTEGRACOES/autentique.py saldo          documentos restantes em cada conta
    python INTEGRACOES/autentique.py documento <id>
"""
import hashlib
import hmac
import json
import os
import sys

import requests

BASE = 'https://api.autentique.com.br/v2/graphql'
TIMEOUT = 60
# tamanho do carimbo de assinatura do Autentique na pagina (medido em PDF assinado, 01/12/2026)
CARIMBO_LARGURA_PCT = 26.4
CARIMBO_ALTURA_PT = 53


# Contas na ordem de uso (pedido do Dr. Alvaro, 09/12/2026): a principal (advkuster@) e a da KF
# (advkusterfrancisco@). Se a principal fica sem documentos no mes (plano Free), cria na seguinte.
CONTAS = (('principal', 'AUTENTIQUE_TOKEN'), ('kf', 'AUTENTIQUE_TOKEN_KF'))
_CONTA_DO_DOC = {}   # doc_id -> token da conta onde ele esta (cache da busca)


def _tokens():
    """[(conta, token)] configurados, na ordem de uso."""
    out = []
    for conta, var in CONTAS:
        t = (os.getenv(var) or '').strip()
        if t and 'AQUI' not in t.upper():
            out.append((conta, t))
    return out


def _token():
    t = _tokens()
    return t[0][1] if t else ''


def configurado():
    return bool(_token())


def sandbox():
    return (os.getenv('AUTENTIQUE_SANDBOX') or '1').strip() not in ('0', 'false', 'False', '')


def _sem_saldo(erro):
    m = str(erro).lower()
    return 'unavailable_credits' in m or 'credit' in m or 'limit' in m


def _gql(query, variables=None, arquivo=None, token=None):
    token = token or _token()
    if not token:
        raise RuntimeError('Autentique nao configurado (AUTENTIQUE_TOKEN no config/.env)')
    headers = {'Authorization': f'Bearer {token}'}
    try:
        if arquivo:
            # GraphQL multipart request: o arquivo entra em variables.file
            operacoes = {'query': query, 'variables': dict(variables or {}, file=None)}
            with open(arquivo, 'rb') as f:
                r = requests.post(BASE, headers=headers, timeout=TIMEOUT, data={
                    'operations': json.dumps(operacoes), 'map': json.dumps({'file': ['variables.file']}),
                }, files={'file': (os.path.basename(arquivo), f, 'application/pdf')})
        else:
            r = requests.post(BASE, headers=headers, timeout=TIMEOUT,
                              json={'query': query, 'variables': variables or {}})
    except requests.RequestException as e:
        raise RuntimeError(f'Autentique fora do ar: {type(e).__name__}: {e}') from e
    try:
        j = r.json()
    except ValueError:
        raise RuntimeError(f'Autentique HTTP {r.status_code}: {r.text[:300]}')
    if j.get('errors'):
        raise RuntimeError('Autentique: ' + '; '.join(str(e.get('message')) for e in j['errors']))
    return j.get('data') or {}


CRIAR = """
mutation Criar($document: DocumentInput!, $signers: [SignerInput!]!, $file: Upload!,
               $folder_id: UUID, $sandbox: Boolean) {
  createDocument(document: $document, signers: $signers, file: $file,
                 folder_id: $folder_id, sandbox: $sandbox) {
    id name created_at
    signatures { public_id name action { name } link { short_link } }
  }
}"""


def _pasta_na_conta(pasta_id, token_origem, token_destino):
    """Mesma pasta (pelo nome) na outra conta; '' se nao existir la."""
    if not pasta_id:
        return ''
    try:
        nome = next((p['name'] for p in pastas(token=token_origem) if p['id'] == pasta_id), '')
        if not nome:
            return ''
        return next((p['id'] for p in pastas(token=token_destino)
                     if p['name'].strip().lower() == nome.strip().lower()), '')
    except RuntimeError:
        return ''


def _criar(variaveis, pdf):
    """createDocument na primeira conta com saldo. Devolve (dados, conta)."""
    contas = _tokens()
    if not contas:
        raise RuntimeError('Autentique nao configurado (AUTENTIQUE_TOKEN no config/.env)')
    erro = None
    for i, (conta, tok) in enumerate(contas):
        v = dict(variaveis)
        if i > 0 and v.get('folder_id'):
            v['folder_id'] = _pasta_na_conta(v['folder_id'], contas[0][1], tok)
            if not v['folder_id']:
                v.pop('folder_id')
        try:
            d = _gql(CRIAR, v, arquivo=pdf, token=tok)['createDocument']
            _CONTA_DO_DOC[d['id']] = tok
            return d, conta
        except RuntimeError as e:
            if not _sem_saldo(e):
                raise
            erro = e
    raise RuntimeError(f'Autentique: todas as contas sem saldo ({erro})')


def posicao_assinatura(pdf, signatario):
    """
    Posicao da assinatura no campo certo: a linha "____" logo acima do nome do signatario
    (procuracao, contrato, recibo do escritorio). Procura da ultima pagina para a primeira.
    Devolve o PositionInput do Autentique (x/y em % da pagina, z = pagina) ou None se nao achar
    - nesse caso o Autentique poe a assinatura so na pagina de autenticacao, como antes.
    """
    try:
        import pymupdf
    except ImportError:
        return None
    alvo = ' '.join((signatario or '').split()).upper()
    with pymupdf.open(pdf) as doc:
        for n in range(len(doc) - 1, -1, -1):
            pagina = doc[n]
            linhas = pagina.search_for('__________')
            if not linhas:
                continue
            nomes = pagina.search_for(alvo) if alvo else []
            if nomes:
                nome = nomes[-1]
                acima = [r for r in linhas if r.y1 <= nome.y0 + 2]
                if not acima:
                    continue
                linha = max(acima, key=lambda r: r.y1)
            else:
                linha = max(linhas, key=lambda r: r.y1)
            # junta os pedacos da mesma linha (search_for devolve trechos de 10 "_")
            mesma = [r for r in linhas if abs(r.y1 - linha.y1) < 2]
            x0, x1 = min(r.x0 for r in mesma), max(r.x1 for r in mesma)
            w, h = pagina.rect.width, pagina.rect.height
            # x/y do Autentique = canto SUPERIOR ESQUERDO do carimbo (~26,4% da largura e ~53 pt de
            # altura). Centraliza o carimbo na linha e o deixa inteiro ACIMA dela, para nao cobrir o
            # nome do signatario (que fica logo abaixo do traco). Conferido em 01/12/2026.
            x = (x0 + x1) / 2 / w * 100 - CARIMBO_LARGURA_PCT / 2
            y = (linha.y0 - CARIMBO_ALTURA_PT - 3) / h * 100
            return {'x': f'{max(x, 0):.2f}', 'y': f'{max(y, 0):.2f}', 'z': n + 1, 'element': 'SIGNATURE'}
    return None


def criar_documento(nome, pdf, signatario, telefone='', pasta_id='', mensagem='', entrega_whatsapp=False,
                    posicionar=True):
    """
    Cria o documento com UM signatario (a cliente). Devolve
    {'id', 'nome', 'link', 'public_id', 'sandbox', 'posicao'}.

    entrega_whatsapp=False: signatario so por nome; o link volta aqui e o sistema manda na
    conversa. True: o proprio Autentique manda a mensagem dele no WhatsApp do telefone.
    posicionar=True: a assinatura vai na linha de assinatura do PDF (posicao_assinatura).
    """
    signer = {'name': signatario, 'action': 'SIGN'}
    if entrega_whatsapp:
        d = ''.join(c for c in str(telefone) if c.isdigit())
        signer = {'phone': '+' + (d if d.startswith('55') else '55' + d),
                  'delivery_method': 'DELIVERY_METHOD_WHATSAPP', 'action': 'SIGN'}
    posicao = posicao_assinatura(pdf, signatario) if posicionar else None
    if posicao:
        signer['positions'] = [posicao]
    documento = {'name': nome, 'refusable': True, 'new_signature_style': True}
    if mensagem:
        documento['message'] = mensagem
    variaveis = {'document': documento, 'signers': [signer], 'sandbox': sandbox()}
    if pasta_id:
        variaveis['folder_id'] = pasta_id
    d, conta = _criar(variaveis, pdf)
    assinatura = next((s for s in d.get('signatures') or [] if (s.get('action') or {}).get('name') == 'SIGN'),
                      (d.get('signatures') or [{}])[0])
    return {'id': d['id'], 'nome': d.get('name'), 'public_id': assinatura.get('public_id'),
            'link': (assinatura.get('link') or {}).get('short_link') or '', 'sandbox': variaveis['sandbox'],
            'posicao': posicao, 'conta': conta}


def criar_documento_varios(nome, pdf, signatarios, pasta_id=''):
    """
    Cria o documento com VARIOS signatarios, cada um na sua linha de assinatura.
    signatarios: lista de (nome_do_signatario, posicao) - posicao vem de posicao_assinatura().
    Devolve {'id', 'nome', 'sandbox', 'links': {nome: link_curto}, 'posicoes': {nome: posicao}}.
    Nenhum signatario recebe mensagem: o link volta aqui e quem envia e o escritorio.
    """
    signers = []
    for nome_s, posicao in signatarios:
        s = {'name': nome_s, 'action': 'SIGN'}
        if posicao:
            s['positions'] = [posicao]
        signers.append(s)
    documento = {'name': nome, 'refusable': True, 'new_signature_style': True}
    variaveis = {'document': documento, 'signers': signers, 'sandbox': sandbox()}
    if pasta_id:
        variaveis['folder_id'] = pasta_id
    d, conta = _criar(variaveis, pdf)
    links = {}
    for s in d.get('signatures') or []:
        nome_s = s.get('name')
        if (s.get('action') or {}).get('name') == 'SIGN':
            links[nome_s] = (s.get('link') or {}).get('short_link') or ''
    return {'id': d['id'], 'nome': d.get('name'), 'sandbox': variaveis['sandbox'], 'links': links,
            'posicoes': {n: p for n, p in signatarios}, 'conta': conta}


BUSCAR = """
query Doc($id: UUID!) {
  document(id: $id) {
    id name
    files { original signed }
    signatures { public_id name action { name } signed { created_at } rejected { created_at reason } }
  }
}"""


def _buscar_com_token(doc_id):
    """(documento, token) procurando nas contas; ({}, '') se nao achar em nenhuma."""
    contas = [t for _, t in _tokens()]
    tok = _CONTA_DO_DOC.get(doc_id)
    if tok in contas:
        contas.remove(tok); contas.insert(0, tok)
    erro = None
    for tok in contas:
        try:
            doc = _gql(BUSCAR, {'id': doc_id}, token=tok).get('document') or {}
        except RuntimeError as e:
            erro = e
            continue
        if doc:
            _CONTA_DO_DOC[doc_id] = tok
            return doc, tok
    if erro and len(contas) == 1:
        raise erro
    return {}, ''


def buscar_documento(doc_id):
    return _buscar_com_token(doc_id)[0]


def situacao(doc_id):
    """'ASSINADO', 'RECUSADO' ou 'PENDENTE' (so a assinatura de acao SIGN conta)."""
    doc = buscar_documento(doc_id)
    for s in doc.get('signatures') or []:
        if (s.get('action') or {}).get('name') != 'SIGN':
            continue
        if s.get('rejected'):
            return 'RECUSADO', doc
        if not s.get('signed'):
            return 'PENDENTE', doc
    return ('ASSINADO' if doc.get('signatures') else 'PENDENTE'), doc


def baixar_assinado(doc_id, destino):
    """Salva o PDF assinado em `destino`. Devolve o caminho ou ''."""
    doc, tok = _buscar_com_token(doc_id)
    url = ((doc.get('files') or {}).get('signed') or '')
    if not url:
        return ''
    r = requests.get(url, timeout=120, headers={'Authorization': f'Bearer {tok}'})
    if not r.ok or not r.content:
        return ''
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, 'wb') as f:
        f.write(r.content)
    return destino


def pastas(token=None):
    d = _gql('query { folders(limit: 60, page: 1) { data { id name } } }', token=token)
    return (d.get('folders') or {}).get('data') or []


def saldo():
    """{conta: documentos restantes no ciclo e fim do ciclo} de cada conta configurada."""
    out = {}
    for conta, tok in _tokens():
        try:
            s = (_gql('query { me { subscription { name documents ends_at } } }', token=tok).get('me') or {}).get('subscription') or {}
            out[conta] = s
        except RuntimeError as e:
            out[conta] = {'erro': str(e)}
    return out


# ------------------------------------------------------------------ webhook

def webhook_valido(corpo_bruto, assinatura):
    """Confere o header X-Autentique-Signature (HMAC-SHA256 do corpo com o segredo)."""
    segredo = (os.getenv('AUTENTIQUE_WEBHOOK_SEGREDO') or '').encode()
    if not segredo or not assinatura:
        return False
    esperado = hmac.new(segredo, corpo_bruto, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, str(assinatura).strip().lower())


def ler_evento(evento):
    """{'tipo', 'documento_id'} de um evento de webhook, ou None."""
    ev = (evento or {}).get('event') or {}
    obj = (ev.get('data') or {}).get('object') or {}
    tipo = ev.get('type') or ''
    if not tipo:
        return None
    doc_id = obj.get('id') if tipo.startswith('document.') else (obj.get('document') or obj.get('document_id'))
    if isinstance(doc_id, dict):
        doc_id = doc_id.get('id')
    return {'tipo': tipo, 'documento_id': doc_id or ''}


if __name__ == '__main__':
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
    import ambiente  # noqa: F401  (carrega o .env)

    comando = sys.argv[1] if len(sys.argv) > 1 else ''
    if comando == 'pastas':
        for p in pastas():
            print(f"{p['id']}  {p['name']}")
    elif comando == 'saldo':
        print(json.dumps(saldo(), ensure_ascii=False, indent=2))
    elif comando == 'documento' and len(sys.argv) > 2:
        print(json.dumps(situacao(sys.argv[2]), ensure_ascii=False, indent=2))
    else:
        print(__doc__)
