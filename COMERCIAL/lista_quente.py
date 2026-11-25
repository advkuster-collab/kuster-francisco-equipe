"""
Lista quente para o trafego: publicos personalizados da Meta montados a partir do GrapeCRM.

Tres listas (regras em config/lista_quente.py):
    quente    conversou com o escritorio e nao fechou  -> remarketing
    clientes  ja fechou                                 -> semente do lookalike + exclusao
    exclusao  clientes + quem esta em conversa agora    -> excluir de todo anuncio

Sem --enviar: so gera os CSVs em SAIDA/lista_quente/ (podem ser subidos a mao no
Gerenciador de Anuncios > Publicos). Com --enviar: cria/substitui os publicos na conta
de anuncios (telefone e primeiro nome com hash SHA-256, como a Meta exige) e cria o
lookalike 1% Brasil dos clientes quando a semente tiver tamanho.
Nao mexe em campanha, conjunto, anuncio nem orcamento: so publico.

    python COMERCIAL/main.py lista-quente              gera os CSVs e mostra os numeros
    python COMERCIAL/main.py lista-quente --enviar     sobe/atualiza na Meta (rodar 1x por semana)
"""
import csv
import hashlib
import json
import os
import sys
import unicodedata
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

sys.path.insert(0, os.path.join(ambiente.RAIZ, 'INTEGRACOES'))
import grape  # noqa: E402
import meta_publicos  # noqa: E402
from config import lista_quente as C  # noqa: E402

PASTA = os.path.join(ambiente.SAIDA, 'lista_quente')
REGISTRO = os.path.join(PASTA, 'publicos.json')


# ------------------------------------------------------------------ normalizacao

def telefone(t):
    """+55 com DDD; descarta o que nao for celular/fixo brasileiro valido."""
    d = ''.join(c for c in str(t or '') if c.isdigit())
    if not d.startswith('55'):
        d = '55' + d
    return d if len(d) in (12, 13) else ''


def primeiro_nome(nome):
    n = unicodedata.normalize('NFKD', str(nome or '')).encode('ascii', 'ignore').decode()
    n = ''.join(c for c in n.lower() if c.isalpha() or c.isspace()).split()
    return n[0] if n else ''


def _sha(v):
    return hashlib.sha256(v.encode()).hexdigest() if v else ''


def _data(iso):
    try:
        return datetime.fromisoformat(str(iso).replace('Z', '+00:00'))
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ montagem

def _ids_colunas(titulos):
    ids = {}
    for titulo in titulos:
        try:
            ids[grape.coluna(titulo)['id']] = titulo
        except RuntimeError as e:
            print(f'  aviso: {e} (coluna ignorada; conferir config/lista_quente.py)')
    return ids


def montar():
    col_cliente = _ids_colunas(C.COLUNAS_CLIENTE)
    col_quente = _ids_colunas(C.COLUNAS_QUENTE)
    corte = datetime.now(timezone.utc) - timedelta(days=C.DIAS_EM_CONVERSA)

    clientes, quentes, em_conversa = {}, {}, {}
    descartados = 0
    for t in grape.tickets():
        fone = telefone(t.get('contact_phone'))
        if not fone:
            descartados += 1
            continue
        pessoa = {'telefone': fone, 'nome': primeiro_nome(t.get('contact_name'))}
        col = t.get('kanban_column_id')
        if col in col_cliente:
            clientes[fone] = pessoa
        elif col in col_quente:
            ultima = _data(t.get('last_customer_message_at'))
            if ultima and ultima >= corte:
                em_conversa[fone] = pessoa
            else:
                quentes[fone] = pessoa

    # funil local (SAIDA/funil.json): quem passou de ASSINADO tambem e cliente
    try:
        import funil
        for l in funil._ler():
            if l.get('etapa') in ('ASSINADO', 'DOCUMENTOS', 'INICIAL', 'REVISAO', 'PROTOCOLADO'):
                fone = telefone(l.get('telefone'))
                if fone:
                    clientes[fone] = {'telefone': fone, 'nome': primeiro_nome(l.get('nome'))}
    except Exception as e:  # funil local e opcional
        print(f'  aviso: funil local nao lido ({e})')

    # quem e cliente nunca entra no remarketing (mesmo telefone com dois tickets)
    for fone in clientes:
        quentes.pop(fone, None)
        em_conversa.pop(fone, None)

    exclusao = dict(clientes)
    exclusao.update(em_conversa)
    return {'quente': quentes, 'clientes': clientes, 'exclusao': exclusao}, descartados, len(em_conversa)


def _gravar_csv(chave, pessoas):
    os.makedirs(PASTA, exist_ok=True)
    caminho = os.path.join(PASTA, f'{chave}.csv')
    with open(caminho, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['phone', 'fn', 'country'])
        for p in pessoas.values():
            w.writerow([p['telefone'], p['nome'], 'br'])
    return caminho


def _linhas_hash(pessoas):
    return [[_sha(p['telefone']), _sha(p['nome'])] for p in pessoas.values()]


# ------------------------------------------------------------------ registro dos publicos criados

def _ler_registro():
    try:
        with open(REGISTRO, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def _gravar_registro(reg):
    os.makedirs(PASTA, exist_ok=True)
    with open(REGISTRO, 'w', encoding='utf-8') as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)


# ------------------------------------------------------------------ comando

def rodar(enviar=False):
    if not grape.configurado():
        raise SystemExit('GrapeCRM nao configurado (GRAPE_TOKEN no config/.env)')
    print('Lendo o GrapeCRM...')
    listas, descartados, n_conversa = montar()

    print('\nLISTA QUENTE')
    print('=' * 60)
    for chave, pessoas in listas.items():
        caminho = _gravar_csv(chave, pessoas)
        print(f'  {chave:<10} {len(pessoas):>5} pessoas   {os.path.relpath(caminho, ambiente.RAIZ)}')
    print(f'  (em conversa nos ultimos {C.DIAS_EM_CONVERSA} dias, tirados do remarketing: {n_conversa})')
    print(f'  (sem telefone valido, ignorados: {descartados})')

    n_semente = len(listas['clientes'])
    if n_semente < C.MINIMO_SEMENTE:
        print(f'\n  Semente com {n_semente} clientes: a Meta pede {C.MINIMO_SEMENTE}+ reconhecidos para o lookalike.'
              '\n  Ate la, use o publico "quente" como semente do lookalike (lead que conversou).')

    if not enviar:
        print('\n(modo sombra: nada foi para a Meta. Repita com --enviar para criar/atualizar os publicos.)')
        return

    if not meta_publicos.configurado():
        raise SystemExit('Meta nao configurada: ' + meta_publicos.motivo())
    reg = _ler_registro()
    print('\nSubindo para a Meta...')
    for chave, pessoas in listas.items():
        if not pessoas:
            print(f'  {chave}: vazio, pulado')
            continue
        aud_id = reg.get(chave)
        if not aud_id:
            aud_id = meta_publicos.criar_publico(C.PUBLICOS[chave], 'Gerado por COMERCIAL/lista_quente.py')
            reg[chave] = aud_id
            _gravar_registro(reg)
        meta_publicos.substituir_membros(aud_id, ['PHONE', 'FN'], _linhas_hash(pessoas))
        print(f'  {chave:<10} {len(pessoas):>5} enviados -> publico {aud_id}')

    semente = 'clientes' if n_semente >= C.MINIMO_SEMENTE else 'quente'
    chave_lal = f'lookalike_{semente}'
    if not reg.get(chave_lal) and reg.get(semente):
        nome = C.LOOKALIKE['nome'] if semente == 'clientes' else 'KF | Lookalike 1% BR - lista quente'
        try:
            reg[chave_lal] = meta_publicos.criar_lookalike(nome, reg[semente], C.LOOKALIKE['pais'],
                                                           C.LOOKALIKE['proporcao'])
            _gravar_registro(reg)
            print(f'  lookalike criado a partir de "{semente}" -> {reg[chave_lal]}')
        except meta_publicos.ErroMeta as e:
            print(f'  lookalike NAO criado ({e}). A Meta ainda esta processando a semente: rode de novo amanha.')
    print('\nPronto. Nos conjuntos de anuncio: incluir "quente" (ou o lookalike) e EXCLUIR "exclusao".')


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    rodar('--enviar' in sys.argv)
