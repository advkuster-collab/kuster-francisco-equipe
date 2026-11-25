"""
Pasta da cliente no Drive (Google Drive para computador) e documentos recebidos no WhatsApp.

PASTA_GESTANTE_RAIZ no config/.env (padrao do escritorio):
    G:\\Meu Drive\\KF - ESCRITÓRIO\\19. DIGITAL\\004 - Campanha gestantes\\002 - Clientes
Sem a variavel: CLIENTES/GESTANTE dentro do projeto (nao versionado).

RAIZ/NOME COMPLETO - TELEFONE/
    00 CONTRATACAO/          procuracao + CH (docx, pdf e o ASSINADO do Autentique)
    01..08 ...               um por documento de config/gestante.py -> DOCUMENTOS
    09 ATENDIMENTO .../      conversa inteira com a IA (substitui a transcricao da ligacao no POP 3)
    10 PECAS/ 11 PROTOCOLOS/

Cada arquivo que a lead manda e identificado pela IA (imagem ou PDF) e vai para a subpasta
do documento. O que a IA nao reconhece fica na raiz da pasta, para a equipe olhar.
"""
import base64
import logging
import mimetypes
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

from config.gestante import DOCUMENTOS, SUBPASTAS_CLIENTE  # noqa: E402

log = logging.getLogger('gestante')
MODELO = os.getenv('MODELO_EXTRACAO', 'claude-sonnet-5-5')
LIMITE_BYTES = 20 * 1024 * 1024
IMAGENS = {'image/jpeg', 'image/png', 'image/webp', 'image/gif'}


def raiz():
    return os.getenv('PASTA_GESTANTE_RAIZ') or os.path.join(ambiente.RAIZ, 'CLIENTES', 'GESTANTE')


def _limpo(texto):
    texto = re.sub(r'[<>:"/\\|?*\[\]]', '', str(texto or '')).strip()
    return re.sub(r'\s+', ' ', texto).upper()


def criar(lead):
    """Cria (ou acha) a pasta da cliente. Grava o caminho em lead['pasta']."""
    nome = (lead.get('dados_procuracao') or {}).get('nome') or (lead.get('ficha') or {}).get('nome') \
        or lead.get('nome_whatsapp') or 'SEM NOME'
    base = os.path.join(raiz(), f"{_limpo(nome)} - {lead['telefone']}")
    antiga = lead.get('pasta')
    if antiga and os.path.isdir(antiga):
        if os.path.abspath(antiga) == os.path.abspath(base) or os.path.exists(base):
            return antiga
        os.rename(antiga, base)                          # ganhou o nome completo da procuracao
        for k in ('docx', 'pdf', 'assinado_pdf'):
            c = lead.get('contrato') or {}
            if c.get(k):
                c[k] = c[k].replace(antiga, base)
    for sub in SUBPASTAS_CLIENTE:
        os.makedirs(os.path.join(base, sub), exist_ok=True)
    lead['pasta'] = base
    return base


def subpasta(lead, nome):
    caminho = os.path.join(criar(lead), nome)
    os.makedirs(caminho, exist_ok=True)
    return caminho


def faltando(lead, so_obrigatorios=True):
    recebidos = lead.get('documentos') or {}
    return [d for d in DOCUMENTOS if (d['obrigatorio'] or not so_obrigatorios) and not recebidos.get(d['id'])]


def situacao_documentos(lead):
    """Texto curto para o contexto da IA: o que ja chegou e o que falta."""
    recebidos = lead.get('documentos') or {}
    linhas = []
    for d in DOCUMENTOS:
        marca = 'RECEBIDO' if recebidos.get(d['id']) else ('FALTA (obrigatório)' if d['obrigatorio'] else 'falta')
        linhas.append(f"- {d['id']}: {d['nome']} -> {marca}")
    return '\n'.join(linhas)


# ------------------------------------------------------------------ documento recebido

SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['documento', 'legivel', 'observacao'],
    'properties': {
        'documento': {'type': 'string', 'enum': [d['id'] for d in DOCUMENTOS] + ['OUTRO']},
        'legivel': {'type': 'boolean'},
        'observacao': {'type': 'string', 'description': 'curta; ex.: "só a frente do RG", "foto cortada"'},
    },
}


def _classificar(dados, mime, legenda):
    import ia
    tipos = '\n'.join(f"- {d['id']}: {d['nome']}" for d in DOCUMENTOS)
    sistema = ('Você recebe um arquivo que uma cliente mandou pelo WhatsApp para um processo trabalhista de gestante. '
               f'Diga qual documento é:\n{tipos}\n- OUTRO: qualquer outra coisa.\n'
               'legivel = dá para ler os dados principais. Não transcreva dados pessoais na observação.')
    b64 = base64.b64encode(dados).decode()
    if mime in IMAGENS:
        bloco = {'type': 'image', 'source': {'type': 'base64', 'media_type': mime, 'data': b64}}
    elif mime == 'application/pdf':
        bloco = {'type': 'document', 'source': {'type': 'base64', 'media_type': mime, 'data': b64}}
    else:
        return {'documento': 'OUTRO', 'legivel': True, 'observacao': f'arquivo {mime}: conferir manualmente'}
    conteudo = [bloco, {'type': 'text', 'text': f'Legenda da cliente: {legenda or "(sem legenda)"}'}]
    return ia.json_por_schema(MODELO, sistema, conteudo, SCHEMA, 1000)


def guardar_anexo(lead, url, tipo, legenda='', classificar=True):
    """
    Baixa o arquivo (URL do GrapeCRM), identifica e guarda. Devolve
    {'documento': id|'OUTRO', 'legivel': bool, 'observacao': str, 'arquivo': caminho} ou None se falhou.
    """
    import requests
    try:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
    except requests.RequestException as e:
        log.warning('Anexo nao baixado (%s): %s', lead['telefone'], e)
        return None
    dados = r.content
    if len(dados) > LIMITE_BYTES:
        return {'documento': 'OUTRO', 'legivel': False, 'observacao': 'arquivo grande demais', 'arquivo': ''}
    mime = (r.headers.get('Content-Type') or '').split(';')[0].strip() or mimetypes.guess_type(url)[0] or ''
    if tipo == 'image' and mime not in IMAGENS:
        mime = 'image/jpeg'
    ext = mimetypes.guess_extension(mime) or os.path.splitext(url.split('?')[0])[1] or '.bin'
    ext = '.jpg' if ext in ('.jpe', '.jpeg') else ext
    try:
        r_ia = _classificar(dados, mime, legenda) if classificar else \
            {'documento': 'OUTRO', 'legivel': True, 'observacao': 'sem classificação'}
    except Exception as e:                      # a IA falhar nao pode perder o documento
        log.warning('Documento nao classificado (%s): %s', lead['telefone'], e)
        r_ia = {'documento': 'OUTRO', 'legivel': True, 'observacao': 'IA não classificou: conferir'}
    item = next((d for d in DOCUMENTOS if d['id'] == r_ia['documento']), None)
    destino_dir = subpasta(lead, item['pasta']) if item else criar(lead)
    rotulo = item['id'].upper() if item else 'CONFERIR'
    n = len(os.listdir(destino_dir)) + 1
    arquivo = os.path.join(destino_dir, f'{rotulo} {n:02d}{ext}')
    with open(arquivo, 'wb') as f:
        f.write(dados)
    if item and r_ia['legivel']:
        lead.setdefault('documentos', {}).setdefault(item['id'], []).append(os.path.basename(arquivo))
    return dict(r_ia, arquivo=arquivo)


def salvar_conversa(lead):
    """Conversa inteira em texto na pasta 09 (insumo da inicial, como a transcricao da ligacao)."""
    destino = os.path.join(subpasta(lead, SUBPASTAS_CLIENTE[9]), 'CONVERSA COM A IA.txt')
    with open(destino, 'w', encoding='utf-8') as f:
        f.write(f"Atendimento automático - produto gestante - WhatsApp {lead['telefone']}\n\n")
        for h in lead.get('historico', []):
            f.write(f"[{h['quando']}] {h['de'].upper()}: {h['texto']}\n")
        f.write('\n--- FICHA ---\n')
        for k, v in (lead.get('ficha') or {}).items():
            if v:
                f.write(f'{k}: {v}\n')
    return destino
