"""
Recibo do acerto com o cliente quando o alvara cai na conta da KF.

Pedido do Dr. Alvaro (16/12/2026). Fluxo:
  1. ALVARA NA CONTA DA KF (e-mail do SIDEJUD/TJSC, lido pela rotina de depositos, ou dados a mao)
     -> recibo .docx + .pdf na pasta do caso no Drive, com o proximo numero da sequencia
     -> verifica se a KF comprou o credito do cliente ou se ele tem debito com a KF/advogado
     -> tarefa no ADVBOX ao responsavel do card: "RECIBO PRONTO, CONFERIR e chamar o cliente"
  2. RECIBO ASSINADO salvo na pasta (escaneado = fisico; Autentique/gov.br/ZapSign = digital)
     -> identifica sozinho, numera o arquivo, tarefa a Rita para lancar os honorarios e encerra o card
Cada tarefa diz no fim qual e o PROXIMO PASSO do sistema, para quem le o card.

Regras do recibo:
  - modelo proprio (nunca copiar o recibo de outro cliente: o print e a nota de rodape vinham junto)
  - conta: valor do alvara - sucumbencia = base; honorarios contratuais (% do contrato) sobre a base;
    o restante e do cliente; debito com a KF ou cessao de credito desconta do valor do cliente
  - chave PIX SEMPRE em vermelho, com a observacao de pagamento a terceiro (o advogado preenche)
  - o que o sistema nao sabe sai em vermelho com [CONFERIR]: o advogado confere antes de chamar o cliente
  - nada e enviado ao cliente: cada advogado fala com o seu cliente pelo proprio numero

Uso:
  python FINANCEIRO/main.py recibo gerar 0000000-00.2026.8.24.0035 --valor 10000,00 --liberacao 01/12/2026
         --sucumbencia 1000,00 --sucumbencia-obs "10% sobre R$ 10.000,00" [--percentual 30]
         [--pasta "G:\\...\\000 - CS"] [--print alvara.png] [--criar-tarefas]
  python FINANCEIRO/main.py recibo acompanhar [--criar-tarefas]     procura os recibos assinados
  python FINANCEIRO/main.py recibo lista                            recibos em aberto
Gerar de novo o mesmo processo (ex.: com a sucumbencia) sobrescreve o recibo enquanto nao foi assinado.
"""
import json
import os
import re
import sys
import unicodedata
from datetime import date, datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

from config.equipe import CARGOS, remetente_maquina  # noqa: E402

KF_CNPJ = '38949535000186'
DRIVE_CLIENTES = os.getenv('PASTA_DRIVE_CLIENTES') or r'G:\Meu Drive\KF - ESCRITÓRIO\1. CLIENTES'
REGISTRO = os.getenv('RECIBOS_REGISTRO') or os.path.join(ambiente.SAIDA, 'financeiro', 'recibos', 'registro.json')
CIDADE = 'Ituporanga-SC'

TIPO_TAREFA_RECIBO = 'PAGAR/REPASSAR VALOR PARA CLIENTE'
TIPO_TAREFA_RITA = 'LANÇAR HONORÁRIOS'
TIPO_TAREFA_RESERVA = 'INFORMAÇÃO'
ETAPA_RECIBO = 'EXECUÇÃO JULGADA (ENTRE EM CONTATO CONOSCO)'
ETAPA_ENCERRADO = 'ARQUIVADO/ENCERRADO'

VERMELHO = (0xC0, 0x00, 0x00)
OBS_PIX = ('[CONFERIR: CHAVE PIX DO CLIENTE. Se for de terceiro, acrescentar: "O cliente solicita e '
           'aceita que o pagamento seja feito ao terceiro titular desta chave."]')

# Palavras que indicam compra do credito pela KF ou debito do cliente (nome de arquivo e lancamento)
SINAIS_DEBITO = re.compile(r'cess[aã]o|cedente|compra\s+(?:de|do)\s+cr[eé]dito|adiantamento|empr[eé]stimo|'
                           r'confiss[aã]o\s+de\s+d[ií]vida|nota\s+promiss|vale\b', re.I)
ETAPAS_DEBITO = ('COBRAR CLIENTE', 'AGUARDANDO PAGAMENTO CLIENTE')


# ------------------------------------------------------------------ utilidades

def advbox_ligado():
    """Token no .env e sem RECIBO_SEM_ADVBOX=1 (chave para teste: nao le nem grava nada no ADVBOX)."""
    return ambiente.tem_credencial('ADVBOX_API_TOKEN') and os.getenv('RECIBO_SEM_ADVBOX', '').strip() != '1'


def _sem_acento(s):
    return ''.join(c for c in unicodedata.normalize('NFD', str(s or '')) if not unicodedata.combining(c))


def _norm(s):
    return re.sub(r'\s+', ' ', _sem_acento(s).upper()).strip()


def _digitos(s):
    return re.sub(r'\D', '', str(s or ''))


def valor(s):
    """'10.000,00' / 'R$5.841,40' / 10000.0 -> 10000.0"""
    if isinstance(s, (int, float)):
        return round(float(s), 2)
    t = str(s).replace('R$', '').strip()
    if ',' in t:
        t = t.replace('.', '').replace(',', '.')
    return round(float(t), 2)


def brl(v):
    return f'{v:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


_UNID = ['', 'um', 'dois', 'três', 'quatro', 'cinco', 'seis', 'sete', 'oito', 'nove', 'dez', 'onze', 'doze',
         'treze', 'quatorze', 'quinze', 'dezesseis', 'dezessete', 'dezoito', 'dezenove']
_DEZ = ['', '', 'vinte', 'trinta', 'quarenta', 'cinquenta', 'sessenta', 'setenta', 'oitenta', 'noventa']
_CEM = ['', 'cento', 'duzentos', 'trezentos', 'quatrocentos', 'quinhentos', 'seiscentos', 'setecentos',
        'oitocentos', 'novecentos']


def _ate_mil(n):
    if n == 100:
        return 'cem'
    partes = []
    c, r = divmod(n, 100)
    if c:
        partes.append(_CEM[c])
    if r < 20:
        if r:
            partes.append(_UNID[r])
    else:
        d, u = divmod(r, 10)
        partes.append(_DEZ[d] + (f' e {_UNID[u]}' if u else ''))
    return ' e '.join(partes)


def _inteiro(n):
    if n == 0:
        return 'zero'
    grupos = []
    for nome_s, nome_p, div in (('milhão', 'milhões', 1_000_000), ('mil', 'mil', 1000), ('', '', 1)):
        g, n = divmod(n, div)
        if not g:
            continue
        if div == 1000:
            grupos.append((g, 'mil' if g == 1 else f'{_ate_mil(g)} mil'))
        elif div == 1_000_000:
            grupos.append((g, f'{_ate_mil(g)} {nome_s if g == 1 else nome_p}'))
        else:
            grupos.append((g, _ate_mil(g)))
    texto = grupos[0][1]
    for g, t in grupos[1:]:
        # "e" antes do ultimo grupo quando ele e < 100 ou centena redonda; senao, virgula
        texto += (' e ' if (g < 100 or g % 100 == 0) else ', ') + t
    return texto


def extenso(v):
    reais, cent = divmod(round(v * 100), 100)
    partes = []
    if reais:
        t = _inteiro(reais)
        de = ' de' if reais % 1_000_000 == 0 else ''
        partes.append(f"{t}{de} {'real' if reais == 1 else 'reais'}")
    if cent:
        partes.append(f"{_inteiro(cent)} {'centavo' if cent == 1 else 'centavos'}")
    return ' e '.join(partes) or 'zero reais'


MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro',
         'novembro', 'dezembro']


def data_por_extenso(d):
    return f'{d.day} de {MESES[d.month - 1]} de {d.year}'


def _caminho_legivel(p):
    """Caminho sem barra invertida (o texto de tarefa do ADVBOX nao aceita barra invertida)."""
    rel = os.path.relpath(p, DRIVE_CLIENTES) if p.lower().startswith(DRIVE_CLIENTES.lower()) else p
    return ' / '.join(x for x in re.split(r'[\\/]+', rel) if x)


# ------------------------------------------------------------------ e-mail do SIDEJUD

CAMPOS_SIDEJUD = {
    'subconta': r'Subconta:\s*([\d.\-]+)',
    'valor': r'Valor\s+l[ií]quido\s+transferido\s+para\s+parte:\s*R\$\s*([\d.,]+)',
    'saque': r'Tipo\s+de\s+saque:\s*["\']?(\w+)',
    'beneficiado': r'Beneficiado:\s*(.+)',
    'documento': r'CPF/CNPJ:\s*([\d./\-]+)',
    'liberacao': r'Data\s+da\s+libera[cç][aã]o:\s*(\d{2}/\d{2}/\d{4})',
    'processo': r'N[uú]mero\s+processo\s+CNJ:\s*(\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4})',
    'conta': r'(?m)^\s*Conta:\s*([\d\-]+)',
}


def ler_sidejud(corpo):
    """Campos do e-mail 'Confirmacao de transferencia bancaria' do SIDEJUD (TJSC). {} se nao for um."""
    dados = {}
    for k, rx in CAMPOS_SIDEJUD.items():
        m = re.search(rx, corpo or '', re.I)
        if m:
            dados[k] = m.group(1).strip()
    if 'valor' not in dados or 'processo' not in dados:
        return {}
    ini = re.search(r'Juiz\(a\)\s+autorizador', corpo, re.I)
    fim = re.search(r'Comprovante\s+de\s+libera[cç][aã]o:.*', corpo, re.I)
    if ini:
        trecho = corpo[ini.start():fim.end() if fim else len(corpo)]
        dados['linhas'] = [x.strip() for x in trecho.splitlines() if x.strip() and ':' in x]
    dados['para_kf'] = _digitos(dados.get('documento')) == KF_CNPJ
    return dados


# ------------------------------------------------------------------ pasta do caso e dados do processo

def _arquivos_texto(pasta, limite=40):
    """(caminho, texto) dos .docx da pasta (e subpastas imediatas), mais recentes primeiro."""
    import docx
    achados = []
    for raiz, _, nomes in os.walk(pasta):
        if raiz.count(os.sep) - pasta.count(os.sep) > 1:
            continue
        for n in nomes:
            if n.lower().endswith('.docx') and not n.startswith('~'):
                achados.append(os.path.join(raiz, n))
    achados.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    for p in achados[:limite]:
        try:
            d = docx.Document(p)
            yield p, '\n'.join(x.text for x in d.paragraphs)
        except Exception:
            continue


def achar_pasta(nome_cliente):
    """Pasta do caso no Drive: entre as pastas com o nome do cliente (ate 2 niveis em 1. CLIENTES),
    a subpasta com o arquivo mexido mais recentemente. Devolve (pasta, candidatas)."""
    if not os.path.isdir(DRIVE_CLIENTES):
        return '', []
    alvo = _norm(nome_cliente)
    candidatas = []
    for n1 in os.scandir(DRIVE_CLIENTES):
        if not n1.is_dir():
            continue
        if alvo in _norm(n1.name):
            candidatas.append(n1.path)
            continue
        try:
            for n2 in os.scandir(n1.path):
                if n2.is_dir() and alvo in _norm(n2.name):
                    candidatas.append(n2.path)
        except OSError:
            continue
    melhor, quando = '', 0
    for c in candidatas:
        for raiz, _, nomes in os.walk(c):
            for n in nomes:
                try:
                    t = os.path.getmtime(os.path.join(raiz, n))
                except OSError:
                    continue
                if t > quando:
                    melhor, quando = raiz, t
    return melhor, candidatas


def proximo_numero(pasta):
    maior = 0
    for n in os.listdir(pasta):
        m = re.match(r'^(\d{1,4})\s*[.\-]', n)
        if m:
            maior = max(maior, int(m.group(1)))
    return f'{maior + 1:03d}'


def percentual_contrato(pasta):
    """Percentual dos honorarios contratuais escrito nas pecas da pasta (ex.: pedido de reserva no
    cumprimento de sentenca). (percentual, arquivo) ou (None, '')."""
    rx = re.compile(r'honor[aá]rios\s+contratuais[^.%]{0,160}?(\d{1,2})\s*%', re.I)
    for p, texto in _arquivos_texto(pasta):
        m = rx.search(texto)
        if m:
            return int(m.group(1)), os.path.basename(p)
    return None, ''


def processo_origem(pasta, cnj):
    rx = re.compile(r'Processo\s+n[.º°]?\s*(\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4})', re.I)
    for _, texto in _arquivos_texto(pasta):
        m = rx.search(texto[:2000])
        if m and _digitos(m.group(1)) != _digitos(cnj):
            return m.group(1)
    return ''


_VARIANTES = {'A': 'AÁÀÂÃ', 'E': 'EÉÊ', 'I': 'IÍ', 'O': 'OÓÔÕ', 'U': 'UÚÜ', 'C': 'CÇ'}


def nome_nas_pecas(pasta, nome):
    """O ADVBOX guarda o nome sem acento (JOAO); nas pecas ele esta certo (JOÃO). '' se nao achar."""
    letras = []
    for ch in _norm(nome):
        if ch == ' ':
            letras.append(r'\s+')
        else:
            v = _VARIANTES.get(ch, ch)
            letras.append(f'[{re.escape(v)}{re.escape(v.lower())}]')
    rx = re.compile(r'\b' + ''.join(letras) + r'\b')
    for _, texto in _arquivos_texto(pasta):
        m = rx.search(texto)
        if m:
            return ' '.join(m.group(0).split())
    return ''


def cpf_nas_pecas(pasta, nome):
    alvo = _norm(nome)
    for _, texto in _arquivos_texto(pasta):
        t = _norm(texto)
        i = t.find(alvo)
        if i >= 0:
            m = re.search(r'CPF[^\d]{0,30}(\d{3}\.?\d{3}\.?\d{3}-?\d{2})', t[i:i + 600])
            if m:
                d = _digitos(m.group(1))
                return f'{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}'
    return ''


def card_do_processo(cnj):
    from advbox_integration import buscar_processo
    cards = [p for p in buscar_processo(numero_processo=cnj) or []
             if _digitos(p.get('process_number')) == _digitos(cnj)]
    return cards[0] if cards else None


# ------------------------------------------------------------------ debitos e cessao de credito

def verificar_debitos(card, nome, cpf, pastas):
    """Compra do credito pela KF ou debito do cliente com a KF/advogado.
    Devolve (achados, conferido): achados = [{'descricao', 'valor' (ou None), 'fonte'}]."""
    achados, conferido = [], []
    if advbox_ligado():
        from advbox_integration import buscar_processo, listar_transacoes, obter_cliente
        filtros = {'customer_identification': cpf} if cpf else {'customer_name': nome}
        try:
            trans = listar_transacoes(filtros)
            conferido.append(f'financeiro do ADVBOX ({len(trans)} lançamento(s) do cliente)')
            for t in trans:
                desc = t.get('description') or ''
                pendente = t.get('entry_type') == 'income' and not t.get('date_payment')
                if pendente or SINAIS_DEBITO.search(desc):
                    achados.append({'descricao': f"{t.get('category') or ''} - {desc[:90]} (venc. {t.get('date_due')})",
                                    'valor': float(t['amount']) if pendente and t.get('amount') else None,
                                    'fonte': f"ADVBOX lançamento {t.get('id')}"})
        except Exception as e:
            conferido.append(f'financeiro do ADVBOX FALHOU ({e})')
        try:
            outros = []
            for c in (card or {}).get('customers') or []:
                if _norm(c.get('name')) == _norm(nome):
                    outros = (obter_cliente(c['customer_id']) or {}).get('lawsuits') or []
            for lw in outros:
                if lw.get('lawsuit_id') == (card or {}).get('id'):
                    continue
                for p in buscar_processo(numero_processo=lw.get('process_number')) or []:
                    if p.get('id') == lw.get('lawsuit_id') and (p.get('stage') or '').upper() in ETAPAS_DEBITO:
                        achados.append({'descricao': f"card {p['id']} em {p['stage']}", 'valor': None,
                                        'fonte': 'ADVBOX'})
            conferido.append(f'outros cards do cliente no ADVBOX ({max(len(outros) - 1, 0)})')
        except Exception as e:
            conferido.append(f'cards do cliente FALHOU ({e})')
    vistos = 0
    for pasta in pastas:
        for raiz, _, nomes in os.walk(pasta):
            for n in nomes:
                vistos += 1
                if SINAIS_DEBITO.search(_sem_acento(n)):
                    achados.append({'descricao': f'arquivo "{n}"', 'valor': None, 'fonte': _caminho_legivel(raiz)})
    conferido.append(f'nomes dos arquivos das pastas do cliente no Drive ({vistos})')
    return achados, conferido


# ------------------------------------------------------------------ calculo e documento

def calcular(valor_alvara, sucumbencia, percentual, descontos):
    base = round(valor_alvara - (sucumbencia or 0), 2)
    honor = round(base * percentual / 100, 2) if percentual else None
    cliente = round(base - honor, 2) if honor is not None else None
    soma_desc = round(sum(d['valor'] for d in descontos if d.get('valor')), 2)
    liquido = round(cliente - soma_desc, 2) if cliente is not None else None
    return {'alvara': valor_alvara, 'sucumbencia': sucumbencia, 'base': base, 'percentual': percentual,
            'honorarios': honor, 'cliente': cliente, 'descontos': soma_desc, 'liquido': liquido}


def montar_recibo(caminho, cliente, cpf, cnj, origem, alvara, conta, descontos, imagem=''):
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    d = docx.Document()
    sec = d.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(3)
    sec.top_margin, sec.bottom_margin = Cm(2.5), Cm(2.5)
    st = d.styles['Normal']
    st.font.name, st.font.size = 'Verdana', Pt(11)
    st.element.rPr.rFonts.set(qn('w:eastAsia'), 'Verdana')
    st.paragraph_format.space_after = Pt(0)
    st.paragraph_format.line_spacing = 1.15

    def par(alinh=WD_ALIGN_PARAGRAPH.JUSTIFY, recuo=False, antes=0, depois=6):
        p = d.add_paragraph()
        p.alignment = alinh
        p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(antes), Pt(depois)
        if recuo:
            p.paragraph_format.first_line_indent = Cm(1.5)
        return p

    def run(p, texto, negrito=False, sublinhado=False, vermelho=False, tamanho=None):
        for pedaco in re.split(r'(\[CONFERIR[^\]]*\])', texto):
            if not pedaco:
                continue
            r = p.add_run(pedaco)
            r.bold, r.underline = negrito, sublinhado
            if vermelho or pedaco.startswith('[CONFERIR'):
                r.bold, r.font.color.rgb = True, RGBColor(*VERMELHO)
            if tamanho:
                r.font.size = Pt(tamanho)
        return p

    run(par(WD_ALIGN_PARAGRAPH.CENTER, depois=18), 'RECIBO', negrito=True)

    imp = conta['liquido']
    p = par(recuo=True, depois=12)
    run(p, f'Eu, {cliente.upper()}, CPF n. {cpf or "[CONFERIR: CPF]"}, ')
    run(p, 'RECEBI', negrito=True, sublinhado=True)
    run(p, ' de KÜSTER & FRANCISCO/ALVARO KÜSTER a importância de ')
    if imp is not None:
        run(p, f'R$ {brl(imp)}', negrito=True)
        run(p, f' ({extenso(imp)})')
    else:
        run(p, 'R$ [CONFERIR: VALOR]')
    run(p, ', referente ao processo n. ')
    run(p, cnj, negrito=True)
    if origem:
        run(p, f' (cumprimento de sentença dos autos n. {origem})')
    run(p, ', conforme discriminação que segue:')

    p = par(recuo=True, depois=10)
    lib = f"alvará liberado em {alvara['liberacao']}" if alvara.get('liberacao') else 'alvará'
    sub = f", subconta {alvara['subconta']}" if alvara.get('subconta') else ''
    run(p, f'Valor depositado na conta do escritório ({lib}{sub}): ')
    run(p, f"R$ {brl(conta['alvara'])}", negrito=True, sublinhado=True)

    if (imagem and os.path.exists(imagem)) or alvara.get('linhas'):
        # dados do alvara numa moldura, como no recibo de costume
        t = d.add_table(rows=1, cols=1)
        t.style = 'Table Grid'
        cel = t.rows[0].cells[0]
        if imagem and os.path.exists(imagem):
            from PIL import Image
            w, h = Image.open(imagem).size
            largura = min(14.0, 9.5 * w / h)          # no maximo 9,5 cm de altura: cabe numa pagina
            pp = cel.paragraphs[0]
            pp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pp.add_run().add_picture(imagem, width=Cm(largura))
        else:
            for i, linha in enumerate(alvara['linhas']):
                pp = cel.paragraphs[0] if i == 0 else cel.add_paragraph()
                pp.paragraph_format.space_after = Pt(1)
                pp.paragraph_format.line_spacing = 1.0
                run(pp, linha, tamanho=8)
        par(depois=4)

    seta = '→ '
    p = par(recuo=True, antes=4, depois=2)
    if conta['sucumbencia']:
        run(p, f"{seta}R$ {brl(conta['alvara'])} (conta) – R$ {brl(conta['sucumbencia'])} (sucumbência"
               f"{': ' + alvara['sucumbencia_obs'] if alvara.get('sucumbencia_obs') else ''}) = ")
        run(p, f"R$ {brl(conta['base'])}", negrito=True)
    else:
        run(p, f"{seta}R$ {brl(conta['alvara'])} (conta) [CONFERIR: há honorários de sucumbência neste valor? "
               'Se houver, gerar de novo com --sucumbencia]')
    p = par(recuo=True, depois=2)
    if conta['honorarios'] is not None:
        run(p, f"{seta}Honorários ({conta['percentual']}%) = ")
        run(p, f"R$ {brl(conta['honorarios'])}", negrito=True)
        p = par(recuo=True, depois=2)
        run(p, f"{seta}Valor cliente ({100 - conta['percentual']}%) = ")
        run(p, f"R$ {brl(conta['cliente'])}", negrito=True)
    else:
        run(p, f'{seta}Honorários ([CONFERIR: percentual do contrato]) = [CONFERIR]')
    for x in descontos:
        p = par(recuo=True, depois=2)
        v = f"R$ {brl(x['valor'])}" if x.get('valor') else 'R$ [CONFERIR: valor]'
        run(p, f"{seta}(–) [CONFERIR: desconto - {x['descricao']}] = {v}")
    if descontos and conta['liquido'] is not None:
        p = par(recuo=True, depois=2)
        run(p, f'{seta}Valor líquido a pagar ao cliente = ')
        run(p, f"R$ {brl(conta['liquido'])}", negrito=True)

    p = par(antes=12, depois=18)
    run(p, 'PIX ', negrito=True)
    run(p, OBS_PIX, vermelho=True)

    fim = [run(par(WD_ALIGN_PARAGRAPH.CENTER, depois=36), f'{CIDADE}, {data_por_extenso(date.today())}.'),
           run(par(WD_ALIGN_PARAGRAPH.CENTER, depois=0), '_' * 38),
           run(par(WD_ALIGN_PARAGRAPH.CENTER), cliente.title() if cliente.isupper() else cliente)]
    for p in fim[:-1]:
        p.paragraph_format.keep_with_next = True    # data e assinatura nunca ficam sozinhas na pagina 2
    d.save(caminho)
    return caminho


# ------------------------------------------------------------------ registro

def ler_registro():
    try:
        with open(REGISTRO, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


def gravar_registro(reg):
    os.makedirs(os.path.dirname(REGISTRO), exist_ok=True)
    with open(REGISTRO, 'w', encoding='utf-8') as f:
        json.dump(reg, f, ensure_ascii=False, indent=1)


# ------------------------------------------------------------------ ADVBOX

def _tipo(nome, reserva=TIPO_TAREFA_RESERVA):
    from advbox_integration import buscar_tipo_tarefa
    return buscar_tipo_tarefa(nome) or buscar_tipo_tarefa(reserva)


def _etapa(nome):
    from advbox_integration import carregar_settings
    for s in carregar_settings().get('stages', []):
        if s.get('stage', '').upper() == nome.upper():
            return s['id']
    return None


def criar_tarefa(lawsuit_id, destinatario, tipo, texto, importante=True):
    from advbox_integration import _request
    assert '\\' not in texto, 'texto de tarefa com barra invertida'
    payload = {'lawsuits_id': str(lawsuit_id), 'start_date': date.today().isoformat(),
               'from': str(remetente_maquina()), 'guests': [str(destinatario)], 'tasks_id': str(tipo),
               'comments': texto}
    if importante:
        payload['important'] = True
    r = _request('POST', '/posts', json_data=payload)
    return (r or {}).get('posts_id') if r and r.get('success') else None


def mover_card(lawsuit_id, etapa):
    from advbox_integration import atualizar_processo
    sid = _etapa(etapa)
    if not sid:
        return False
    r = atualizar_processo(lawsuit_id, {'stages_id': sid})
    return bool(r and r.get('success'))


def texto_tarefa_recibo(item):
    c, v = item, item['conta']
    partes = [f"RECIBO PRONTO, CONFERIR e chamar o cliente. Alvará de R$ {brl(v['alvara'])}"
              f"{' liberado em ' + c['alvara']['liberacao'] if c['alvara'].get('liberacao') else ''}"
              f"{' na conta ' + c['alvara']['conta'] if c['alvara'].get('conta') else ''}."]
    if v['sucumbencia']:
        partes.append(f"Sucumbência R$ {brl(v['sucumbencia'])}; base R$ {brl(v['base'])}.")
    else:
        partes.append('CONFERIR se há sucumbência no valor (o recibo saiu sem desconto de sucumbência).')
    if v['honorarios'] is not None:
        partes.append(f"Honorários {v['percentual']}% R$ {brl(v['honorarios'])} ({c['fonte_percentual']}); "
                      f"cliente R$ {brl(v['cliente'])}.")
    else:
        partes.append('CONFERIR o percentual do contrato (não achei nas peças da pasta).')
    if c['debitos']:
        partes.append('ATENÇÃO, possível débito ou cessão de crédito, conferir e descontar: '
                      + '; '.join(f"{x['descricao']} ({x['fonte']})" for x in c['debitos']) + '.')
        if v['descontos']:
            partes.append(f"Já descontado no recibo: R$ {brl(v['descontos'])}; líquido R$ {brl(v['liquido'])}.")
    else:
        partes.append('Débito com a KF ou compra do crédito: nada encontrado em ' + ', '.join(c['conferido'])
                      + '. Débito pessoal com advogado fora do ADVBOX: confirmar.')
    partes.append('Chave PIX em vermelho no recibo, preencher.')
    partes.append(f"Recibo: {_caminho_legivel(c['pasta'])} / {os.path.basename(c['docx'])} (e PDF).")
    partes.append('PRÓXIMO PASSO (sistema): quando o recibo assinado for salvo nesta pasta, escaneado ou assinado '
                  'digitalmente, com "recibo" no nome do arquivo, o sistema identifica sozinho, cria a tarefa da Rita '
                  'para lançar os honorários e encerra este card.')
    return ' '.join(partes)


def texto_tarefa_rita(item, arquivo, forma):
    v = item['conta']
    t = (f"LANÇAR HONORÁRIOS. Recibo assinado ({forma}) pelo cliente {item['cliente']}: "
         f"{_caminho_legivel(os.path.dirname(arquivo))} / {os.path.basename(arquivo)}. "
         f"Alvará R$ {brl(v['alvara'])}")
    if v['sucumbencia']:
        t += f"; sucumbência R$ {brl(v['sucumbencia'])}"
    if v['honorarios'] is not None:
        t += f"; honorários contratuais {v['percentual']}% R$ {brl(v['honorarios'])}"
    if v['liquido'] is not None:
        t += f"; pago ao cliente R$ {brl(v['liquido'])}"
    t += '.'
    conta = item['alvara'].get('conta', '')
    if '600965' in conta:
        t += (' O alvará caiu na 600965-4 (conta dos parceiros): lançar no ADVBOX só o que for repassado '
              'à CONTA PRINCIPAL.')
    t += ' Conferir os valores no recibo assinado antes de lançar.'
    t += (' PRÓXIMO PASSO (sistema): nenhum. O card foi encerrado.' if item.get('encerrar')
          else ' PRÓXIMO PASSO (sistema): nenhum. Saque parcial: o card NÃO foi encerrado.')
    return t


# ------------------------------------------------------------------ gerar

def gerar(cnj, valor_alvara, liberacao='', subconta='', conta_destino='', saque='Total', linhas=None,
          sucumbencia=0.0, sucumbencia_obs='', percentual=None, pasta='', imagem='', cliente='',
          criar=False):
    """Gera (ou refaz, se ainda nao assinado) o recibo. Devolve o item do registro ou None."""
    reg = ler_registro()
    chave = _digitos(cnj)
    antigo = reg.get(chave)
    if antigo and antigo.get('status') == 'assinado':
        print(f'PARADO: o recibo de {cnj} já foi assinado ({antigo.get("assinado_arquivo")}). Nada refeito.')
        return None

    card = card_do_processo(cnj) if advbox_ligado() else None
    if not cliente:
        clientes = [c['name'] for c in (card or {}).get('customers') or []]
        cliente = clientes[0] if clientes else ''
    if not cliente:
        print('PARADO: não achei o cliente no ADVBOX. Informe com --cliente "NOME".')
        return None

    candidatas = []
    if not pasta:
        pasta = (antigo or {}).get('pasta') or ''
    if not pasta:
        pasta, candidatas = achar_pasta(cliente)
    if not pasta or not os.path.isdir(pasta):
        print(f'PARADO: não achei a pasta do caso de {cliente} no Drive. Informe com --pasta.')
        return None

    cpf = ''
    if card:
        from advbox_integration import obter_cliente
        for c in card.get('customers') or []:
            if _norm(c.get('name')) == _norm(cliente):
                cpf = (obter_cliente(c['customer_id']) or {}).get('identification') or ''
    cpf = cpf or cpf_nas_pecas(pasta, cliente)
    cliente = (nome_nas_pecas(pasta, cliente) or cliente).upper()
    fonte_pct = 'informado no comando'
    if percentual is None:
        percentual, arq = percentual_contrato(pasta)
        fonte_pct = f'conforme {arq}' if percentual else ''
    origem = processo_origem(pasta, cnj)
    pastas_cliente = sorted(set(candidatas or achar_pasta(cliente)[1] or [pasta]))
    debitos, conferido = verificar_debitos(card, cliente, cpf, pastas_cliente)
    conta = calcular(valor_alvara, sucumbencia, percentual, debitos)

    if antigo and antigo.get('docx') and os.path.dirname(antigo['docx']) == pasta:
        docx_path = antigo['docx']
    else:
        nome_arq = f"{proximo_numero(pasta)}. Recibo {cliente.title() if cliente.isupper() else cliente}.docx"
        docx_path = os.path.join(pasta, nome_arq)
    alvara = {'liberacao': liberacao, 'subconta': subconta, 'conta': conta_destino, 'saque': saque,
              'linhas': linhas or [], 'sucumbencia_obs': sucumbencia_obs}
    montar_recibo(docx_path, cliente, cpf, cnj, origem, alvara, conta, debitos, imagem)
    from docx_kuster import docx_para_pdf
    pdf = docx_para_pdf(docx_path) or ''

    item = {'processo': cnj, 'cliente': cliente, 'cpf': cpf, 'pasta': pasta, 'docx': docx_path, 'pdf': pdf,
            'criado_em': datetime.now().isoformat(timespec='seconds'), 'alvara': alvara, 'conta': conta,
            'fonte_percentual': fonte_pct, 'debitos': debitos, 'conferido': conferido,
            'lawsuit_id': (card or {}).get('id'), 'responsavel_id': (card or {}).get('responsible_id'),
            'status': 'aguardando_assinatura', 'tarefas': (antigo or {}).get('tarefas', [])}

    print(f'Recibo: {docx_path}' + (f'\nPDF:    {pdf}' if pdf else '\nPDF: FALHOU (sem Word/LibreOffice)'))
    print(f"Conta: alvará {brl(conta['alvara'])} - sucumbência {brl(conta['sucumbencia'] or 0)} = base "
          f"{brl(conta['base'])}; honorários {conta['percentual'] or '?'}% = "
          f"{brl(conta['honorarios']) if conta['honorarios'] is not None else '?'}; cliente "
          f"{brl(conta['liquido']) if conta['liquido'] is not None else '?'}")
    print('Débitos/cessão: ' + ('; '.join(x['descricao'] for x in debitos) if debitos else 'nada encontrado'))
    texto = texto_tarefa_recibo(item)
    print(f'\nTarefa: {texto}')

    if not card:
        print('AVISO: processo fora do ADVBOX; tarefa não criada.')
    elif not criar:
        print('(sem --criar-tarefas: tarefa não criada e card não movido)')
    else:
        destino = item['responsavel_id'] or CARGOS['TITULAR']['advbox_id']
        pid = criar_tarefa(card['id'], destino, _tipo(TIPO_TAREFA_RECIBO), texto)
        print(f"Tarefa {'CRIADA ' + str(pid) if pid else 'FALHOU'} para {card.get('responsible') or 'Dr. Alvaro'}")
        if pid:
            item['tarefas'].append({'tipo': 'recibo', 'id': pid, 'em': item['criado_em']})
        if (card.get('stage') or '').upper() != ETAPA_RECIBO:
            print(f"Card movido para {ETAPA_RECIBO}: {'sim' if mover_card(card['id'], ETAPA_RECIBO) else 'FALHOU'}")
    reg[chave] = item
    gravar_registro(reg)
    return item


def gerar_do_alvara(dados, criar=False):
    """Chamado pela rotina de depositos com o e-mail do SIDEJUD ja lido (ler_sidejud)."""
    return gerar(dados['processo'], valor(dados['valor']), liberacao=dados.get('liberacao', ''),
                 subconta=dados.get('subconta', ''), conta_destino=dados.get('conta', ''),
                 saque=dados.get('saque', 'Total'), linhas=dados.get('linhas'), criar=criar)


# ------------------------------------------------------------------ acompanhar assinatura

RX_DIGITAL = re.compile(r'autentique|zapsign|docusign|clicksign|assinado\s+(?:digital|eletronica)mente|'
                        r'assinatura\s+(?:digital|eletr[oô]nica)|icp-brasil|gov\.br', re.I)


def forma_assinatura(pdf):
    """'digital' (assinatura eletronica no PDF), 'fisico' (escaneado, sem texto) ou '' (nao parece assinado)."""
    try:
        with open(pdf, 'rb') as f:
            bruto = f.read()
        if b'/ByteRange' in bruto or b'/Type /Sig' in bruto or b'/Type/Sig' in bruto:
            return 'digital'
        import pymupdf
        with pymupdf.open(pdf) as doc:
            texto = ''.join(p.get_text() for p in doc)
            imagens = sum(len(p.get_images()) for p in doc)
        if RX_DIGITAL.search(_sem_acento(texto)):
            return 'digital'
        if len(texto.strip()) < 40 and imagens:
            return 'fisico'
    except Exception:
        return ''
    return ''


def acompanhar(criar=False):
    reg = ler_registro()
    abertos = {k: v for k, v in reg.items() if v.get('status') == 'aguardando_assinatura'}
    print(f'=== RECIBOS: {len(abertos)} aguardando assinatura ({datetime.now():%d/%m/%Y %H:%M}) ===')
    erros = 0
    for chave, item in abertos.items():
        pasta = item['pasta']
        if not os.path.isdir(pasta):
            print(f"- {item['processo']}: pasta não encontrada ({pasta})")
            continue
        desde = datetime.fromisoformat(item['criado_em']).timestamp() - 60
        proprios = {os.path.normcase(item.get('docx') or ''), os.path.normcase(item.get('pdf') or '')}
        achado, forma = '', ''
        for n in sorted(os.listdir(pasta)):
            cam = os.path.join(pasta, n)
            if (not n.lower().endswith('.pdf') or os.path.normcase(cam) in proprios
                    or os.path.getmtime(cam) < desde or not re.search(r'recibo|assinad', _sem_acento(n), re.I)):
                continue
            f = forma_assinatura(cam)
            if f:
                achado, forma = cam, f
                break
            print(f"- {item['processo']}: \"{n}\" não parece assinado (tem texto e não tem assinatura digital). Ignorado.")
        if not achado:
            print(f"- {item['processo']} ({item['cliente']}): ainda sem recibo assinado na pasta.")
            continue
        forma_txt = 'físico, escaneado' if forma == 'fisico' else 'digital'
        print(f"- {item['processo']} ({item['cliente']}): ASSINADO ({forma_txt}) -> {os.path.basename(achado)}")
        if not criar:
            print('   (sem --criar-tarefas: nada feito)')
            continue
        # numera o arquivo na sequencia da pasta, se veio sem numero
        if not re.match(r'^\d{1,4}\s*[.\-]', os.path.basename(achado)):
            novo = os.path.join(pasta, f"{proximo_numero(pasta)}. Recibo assinado ({'físico' if forma == 'fisico' else 'digital'}).pdf")
            try:
                os.rename(achado, novo)
                achado = novo
                print(f'   renomeado para {os.path.basename(novo)}')
            except OSError as e:
                print(f'   não consegui renomear ({e}); segue com o nome original')
        item['encerrar'] = (item['alvara'].get('saque') or 'Total').lower().startswith('total')
        if item.get('lawsuit_id') and advbox_ligado():
            rita = CARGOS['RITA']['advbox_id']
            pid = criar_tarefa(item['lawsuit_id'], rita, _tipo(TIPO_TAREFA_RITA), texto_tarefa_rita(item, achado, forma_txt))
            print(f"   tarefa da Rita {'CRIADA ' + str(pid) if pid else 'FALHOU'}")
            if not pid:
                erros += 1
                continue
            item.setdefault('tarefas', []).append({'tipo': 'rita', 'id': pid, 'em': datetime.now().isoformat(timespec='seconds')})
            if item['encerrar']:
                print(f"   card encerrado ({ETAPA_ENCERRADO}): {'sim' if mover_card(item['lawsuit_id'], ETAPA_ENCERRADO) else 'FALHOU'}")
        else:
            print('   AVISO: sem card no ADVBOX ou sem token; tarefa da Rita não criada.')
        item.update({'status': 'assinado', 'assinado_arquivo': achado, 'assinado_forma': forma,
                     'assinado_em': datetime.now().isoformat(timespec='seconds')})
        reg[chave] = item
    if criar:
        gravar_registro(reg)
    return 1 if erros else 0


def listar():
    reg = ler_registro()
    if not reg:
        print('Nenhum recibo registrado.')
    for item in reg.values():
        print(f"{item['status']:<22} {item['processo']}  {item['cliente']}  {item['docx']}")
    return 0


if __name__ == '__main__':
    import argparse
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description='Recibo do acerto com o cliente')
    sub = ap.add_subparsers(dest='acao', required=True)
    g = sub.add_parser('gerar')
    g.add_argument('processo')
    g.add_argument('--valor', required=True, help='valor creditado na conta da KF (ex.: 10000,00)')
    g.add_argument('--liberacao', default='', help='data da liberacao do alvara (dd/mm/aaaa)')
    g.add_argument('--subconta', default='')
    g.add_argument('--conta', default='600965-4', help='conta da KF onde caiu (padrao 600965-4)')
    g.add_argument('--saque', default='Total', help='Total ou Parcial (parcial nao encerra o card)')
    g.add_argument('--sucumbencia', default='0', help='honorarios de sucumbencia dentro do valor')
    g.add_argument('--sucumbencia-obs', default='', help='ex.: "10%% sobre R$ 10.000,00"')
    g.add_argument('--percentual', type=int, help='honorarios contratuais em %% (padrao: lido das pecas)')
    g.add_argument('--pasta', default='', help='pasta do caso no Drive (padrao: achada pelo nome do cliente)')
    g.add_argument('--cliente', default='', help='nome do cliente (padrao: o do card do ADVBOX)')
    g.add_argument('--print', dest='imagem', default='', help='imagem do alvara para por no recibo')
    g.add_argument('--criar-tarefas', action='store_true')
    ac = sub.add_parser('acompanhar')
    ac.add_argument('--criar-tarefas', action='store_true')
    sub.add_parser('lista')
    a = ap.parse_args()
    if a.acao == 'gerar':
        r = gerar(a.processo, valor(a.valor), a.liberacao, a.subconta, a.conta, a.saque, None,
                  valor(a.sucumbencia), a.sucumbencia_obs, a.percentual, a.pasta, a.imagem, a.cliente,
                  a.criar_tarefas)
        sys.exit(0 if r else 1)
    sys.exit(acompanhar(a.criar_tarefas) if a.acao == 'acompanhar' else listar())
