"""
Reativacao de lead - campanha caminhoneiros (POP GERAL 5.2 + POP 004 FOLLOW-UP).

Fluxo:
 1. A vendedora nao fechou (cliente quer entrar a partir de uma data, quer pensar, outro motivo)
    e move o card para "Reativação do lead" no GrapeCRM.
 2. `varrer` ve o card novo na coluna, transcreve as gravacoes recentes de "Gravações Ligações
    gerais" e a IA descobre PELO TEOR DA TRANSCRICAO qual gravacao e a desse cliente.
 3. Com a gravacao certa: a IA analisa a ligacao, faz o resumo do caso e o plano de mensagens
    (se o motivo for data, as mensagens vao para a data combinada). O sistema cria a subpasta
    do cliente em "003 - REATIVAÇÃO DE LEAD" com a ligacao, a transcricao, o resumo e o plano,
    e deixa nota interna no card (com --enviar).
 4. A vendedora revisa o plano (pode editar o .txt) e roda `aprovar`.
 5. `rotina --enviar` (agendada) manda cada mensagem na hora, PELO NUMERO DO TICKET, so se:
    o card ainda esta em Reativacao e o cliente nao respondeu. Respondeu -> card para LIGAR
    e o resto do plano e cancelado (POP 004 regra 1). Sem resposta depois da ultima ->
    card para Follow-up 1 (POP 004).

Comandos (python COMERCIAL/main.py reativacao ...):
    varrer [--enviar] [--incluir-existentes]
    painel
    vincular <ticket_id> "<arquivo da gravacao>" [--enviar]   (quando a IA nao teve certeza)
    aprovar <ticket_id ou telefone> --por "NOME"
    rotina [--enviar]
    exemplo                                                    (caso ficticio, nao toca em nada)

Precisa de ANTHROPIC_API_KEY (IA) e GRAPE_TOKEN. Transcricao: faster-whisper (.venv-transcricao).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

from config import reativacao as C  # noqa: E402

MODELO = os.getenv('MODELO_REATIVACAO') or os.getenv('MODELO_ATENDIMENTO') or 'claude-sonnet-5-5'
DIR = os.path.join(ambiente.SAIDA, 'reativacao')
REGISTRO = os.path.join(DIR, 'registro.json')
TRANSCRICOES = os.path.join(DIR, 'transcricoes')

# statuses do lead
PROCURANDO = 'PROCURANDO GRAVACAO'
CONFERIR = 'CONFERIR GRAVACAO'
SEM_GRAVACAO = 'SEM GRAVACAO'
AGUARDANDO = 'AGUARDANDO APROVACAO'
BLOQUEADO = 'BLOQUEADO - PRAZO'
APROVADO = 'APROVADO'
RESPONDEU = 'RESPONDEU'
CARD_MOVIDO = 'CARD MOVIDO'
FOLLOWUP = 'FOLLOW-UP 1'
LINHA_BASE = 'JA ESTAVA NA COLUNA'


# ------------------------------------------------------------------ registro

def _ler():
    try:
        with open(REGISTRO, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {'gravacoes': {}, 'leads': {}}


def _gravar(reg):
    os.makedirs(DIR, exist_ok=True)
    tmp = REGISTRO + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, REGISTRO)


def _rel(caminho):
    """Caminho para o registro: relativo a pasta da campanha (Drive) ou a SAIDA, para o mesmo
    registro funcionar no Windows (G:) e na VPS (Drive montado pelo rclone)."""
    if not caminho:
        return caminho
    for prefixo, base in (('campanha:', C.CAMPANHA), ('saida:', DIR)):
        try:
            rel = os.path.relpath(caminho, base)
        except ValueError:                      # outro disco no Windows
            continue
        if not rel.startswith('..'):
            return prefixo + rel.replace('\\', '/')
    return caminho


def _abs(caminho):
    if not caminho:
        return caminho
    for prefixo, base in (('campanha:', C.CAMPANHA), ('saida:', DIR)):
        if caminho.startswith(prefixo):
            return os.path.join(base, *caminho[len(prefixo):].split('/'))
    return caminho


def _agora():
    return datetime.now().astimezone()


def _iso(dt):
    return dt.isoformat(timespec='seconds')


def _de_iso(s):
    if not s:
        return None
    dt = datetime.fromisoformat(str(s).replace('Z', '+00:00'))
    return dt if dt.tzinfo else dt.astimezone()


# ------------------------------------------------------------------ utilidades

def _norm(t):
    t = unicodedata.normalize('NFKD', str(t or ''))
    return ' '.join(''.join(c for c in t if not unicodedata.combining(c)).lower().split())


def telefone_br(fone):
    """5547999990000 -> (47) 99999-0000"""
    d = re.sub(r'\D', '', str(fone or ''))
    if d.startswith('55') and len(d) >= 12:
        d = d[2:]
    if len(d) == 11:
        return f'({d[:2]}) {d[2:7]}-{d[7:]}'
    if len(d) == 10:
        return f'({d[:2]}) {d[2:6]}-{d[6:]}'
    return d


def _nome_pasta(nome, fone):
    limpo = re.sub(r'[<>:"/\\|?*]', '', ' '.join(str(nome or 'SEM NOME').split())).upper().strip(' .')
    return f'{limpo} {telefone_br(fone)}'.strip()


# ------------------------------------------------------------------ gravacoes e transcricao

def _chave(caminho):
    st = os.stat(caminho)
    return f'{os.path.basename(caminho)}|{st.st_size}'


def gravacoes_recentes(desde):
    """Arquivos de gravacao (e transcricoes .txt avulsas) das pastas de gravacoes, desde `desde`."""
    achados = []
    limite_estavel = _agora() - timedelta(minutes=3)       # ainda gravando/sincronizando: espera
    for pasta in C.PASTAS_GRAVACOES:
        if not os.path.isdir(pasta):
            continue
        for nome in os.listdir(pasta):
            caminho = os.path.join(pasta, nome)
            ext = os.path.splitext(nome)[1].lower()
            eh_txt = ext == '.txt' and 'transcri' in _norm(nome)
            if not os.path.isfile(caminho) or (ext not in C.EXTENSOES_GRAVACAO and not eh_txt):
                continue
            mtime = datetime.fromtimestamp(os.path.getmtime(caminho)).astimezone()
            if desde <= mtime <= limite_estavel:
                achados.append({'caminho': caminho, 'mtime': mtime, 'txt': eh_txt})
    return sorted(achados, key=lambda g: g['mtime'])


def transcrever(caminho):
    """Transcreve com o faster-whisper. Usa a .venv-transcricao (Python 3.12) se o Python atual nao tiver."""
    try:
        import faster_whisper  # noqa: F401
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import transcricao
        return transcricao.transcrever(caminho)
    except ImportError:
        pass
    py = os.path.join(ambiente.RAIZ, '.venv-transcricao', 'Scripts', 'python.exe')
    if os.name != 'nt':
        py = os.path.join(ambiente.RAIZ, '.venv-transcricao', 'bin', 'python')
    if not os.path.exists(py):
        raise RuntimeError('faster-whisper nao instalado (nem na .venv-transcricao)')
    codigo = ('import sys; sys.path.insert(0, "COMERCIAL"); import transcricao; '
              'sys.stdout.reconfigure(encoding="utf-8"); print(transcricao.transcrever(sys.argv[1]))')
    r = subprocess.run([py, '-c', codigo, caminho], cwd=ambiente.RAIZ, capture_output=True,
                       text=True, encoding='utf-8', env=dict(os.environ, PYTHONUTF8='1'), timeout=3600)
    if r.returncode != 0:
        raise RuntimeError(f'transcricao falhou: {(r.stderr or r.stdout)[-400:]}')
    return r.stdout.strip()


def _transcricao_da_gravacao(reg, g):
    """Transcreve (uma vez so) e guarda em SAIDA/reativacao/transcricoes. Devolve (chave, texto)."""
    chave = _chave(g['caminho'])
    item = reg['gravacoes'].setdefault(chave, {'mtime': _iso(g['mtime'])})
    item['arquivo'] = _rel(g['caminho'])
    if item.get('transcricao') and os.path.exists(_abs(item['transcricao'])):
        with open(_abs(item['transcricao']), encoding='utf-8') as f:
            return chave, f.read()
    if g['txt']:
        with open(g['caminho'], encoding='utf-8', errors='replace') as f:
            texto = f.read()
    else:
        print(f"   transcrevendo {os.path.basename(g['caminho'])} ...")
        texto = transcrever(g['caminho'])
    os.makedirs(TRANSCRICOES, exist_ok=True)
    destino = os.path.join(TRANSCRICOES, re.sub(r'[^\w.-]+', '_', chave) + '.txt')
    with open(destino, 'w', encoding='utf-8') as f:
        f.write(texto)
    item['transcricao'] = _rel(destino)
    return chave, texto


# ------------------------------------------------------------------ IA

def _ia():
    import ia
    return ia


SCHEMA_IDENTIDADE = {
    'type': 'object', 'additionalProperties': False,
    'required': ['nome_cliente', 'empresa', 'cidade', 'telefone_citado', 'resultado', 'resumo_curto'],
    'properties': {
        'nome_cliente': {'type': 'string', 'description': 'como o cliente e chamado na ligacao; vazio se nao aparece'},
        'empresa': {'type': 'string'},
        'cidade': {'type': 'string'},
        'telefone_citado': {'type': 'string'},
        'resultado': {'type': 'string', 'enum': ['FECHOU', 'NAO_FECHOU_DATA', 'NAO_FECHOU_OUTRO_MOTIVO',
                                                 'SEM_CASO', 'NAO_ATENDEU_OU_VAZIA', 'OUTRO']},
        'resumo_curto': {'type': 'string', 'description': '2 linhas: quem e, qual empresa, como terminou'},
    },
}


def identidade(texto):
    """Quem e o cliente desta ligacao, segundo a propria conversa (barato; 1 vez por gravacao)."""
    sistema = (
        f'Voce le a transcricao de uma ligacao comercial de um escritorio de advocacia trabalhista. '
        f'Quem liga e a vendedora {C.VENDEDORA}, da equipe da Dra. Bruna; do outro lado esta um motorista '
        'de caminhao (o cliente). Extraia SO o que aparece na conversa - nunca invente. '
        'O nome do cliente costuma aparecer em "Seu [NOME]" na abertura.')
    return _ia().json_por_schema(MODELO, sistema, f'TRANSCRICAO:\n{texto[:30000]}', SCHEMA_IDENTIDADE, 1500)


SCHEMA_VINCULO = {
    'type': 'object', 'additionalProperties': False,
    'required': ['gravacao', 'confianca', 'justificativa'],
    'properties': {
        'gravacao': {'type': 'string', 'description': 'a CHAVE da gravacao escolhida, ou vazio se nenhuma'},
        'confianca': {'type': 'string', 'enum': ['alta', 'media', 'baixa']},
        'justificativa': {'type': 'string'},
    },
}


def escolher_gravacao(ticket, candidatas):
    """A IA compara o card com o teor de cada gravacao e diz qual e a do cliente."""
    linhas = [f"- CHAVE: {c['chave']}\n  gravada em: {c['mtime']}\n  nome dito na ligacao: {c['id'].get('nome_cliente')}\n"
              f"  empresa: {c['id'].get('empresa')} | cidade: {c['id'].get('cidade')} | telefone citado: "
              f"{c['id'].get('telefone_citado')}\n  como terminou: {c['id'].get('resultado')}\n"
              f"  resumo: {c['id'].get('resumo_curto')}\n  trecho: {c['trecho']}" for c in candidatas]
    sistema = (
        'Voce liga um card do CRM a gravacao certa da ligacao. O card acabou de ser movido para '
        '"Reativação do lead": a vendedora falou com o cliente e ele NAO fechou agora (quer entrar a partir de '
        'uma data, quer pensar, ou outro motivo). Compare nome (o nome no WhatsApp pode ser apelido ou so o '
        'primeiro nome), empresa, valor/assunto do card, data e o teor da conversa. Escolha "alta" so se as '
        'evidencias apontam claramente para uma unica gravacao. Na duvida entre duas, "media". Nenhuma bate: '
        'gravacao vazia e "baixa".')
    conteudo = (f"CARD DO CRM\n nome no WhatsApp: {ticket.get('contact_name')}\n telefone: {ticket.get('contact_phone')}\n"
                f" assunto (vem da simulacao): {ticket.get('subject')}\n ultima mensagem: {ticket.get('last_message')}\n"
                f" movido em: {ticket.get('updated_at')}\n\nGRAVACOES CANDIDATAS\n" + '\n'.join(linhas))
    return _ia().json_por_schema(MODELO, sistema, conteudo, SCHEMA_VINCULO, 1500)


_MSG = {
    'type': 'object', 'additionalProperties': False,
    'required': ['data', 'hora', 'codigo', 'objetivo', 'texto'],
    'properties': {
        'data': {'type': 'string', 'description': 'AAAA-MM-DD'},
        'hora': {'type': 'string', 'description': 'HH:MM'},
        'codigo': {'type': 'string', 'description': 'codigo da peca do banco de follow-ups usada como base (ex.: AG-08)'},
        'objetivo': {'type': 'string'},
        'texto': {'type': 'string'},
    },
}
_LISTA = {'type': 'array', 'items': {'type': 'string'}}
SCHEMA_ANALISE = {
    'type': 'object', 'additionalProperties': False,
    'required': ['nome_completo', 'motivo_tipo', 'motivo', 'data_retorno', 'data_saida_empresa', 'ainda_trabalha',
                 'empresa', 'cidade_uf', 'funcao', 'periodo', 'remuneracao', 'jornada', 'irregularidades',
                 'provas_citadas', 'objecoes', 'indicacoes', 'pontos_a_confirmar', 'resumo', 'mensagens'],
    'properties': {
        'nome_completo': {'type': 'string'},
        'motivo_tipo': {'type': 'string', 'enum': ['DATA', 'QUER_PENSAR', 'OBJECAO', 'OUTRO']},
        'motivo': {'type': 'string', 'description': 'por que nao fechou agora, com as palavras do cliente'},
        'data_retorno': {'type': 'string', 'description': 'AAAA-MM-DD combinada para retomar; vazio se nao houve'},
        'data_saida_empresa': {'type': 'string', 'description': 'AAAA-MM-DD ou AAAA-MM; vazio se nao disse'},
        'ainda_trabalha': {'type': 'boolean'},
        'empresa': {'type': 'string'}, 'cidade_uf': {'type': 'string'}, 'funcao': {'type': 'string'},
        'periodo': {'type': 'string'}, 'remuneracao': {'type': 'string'}, 'jornada': {'type': 'string'},
        'irregularidades': _LISTA, 'provas_citadas': _LISTA, 'objecoes': _LISTA, 'indicacoes': _LISTA,
        'pontos_a_confirmar': _LISTA,
        'resumo': {'type': 'string', 'description': 'resumo do caso em 1 a 3 paragrafos, para a equipe'},
        'mensagens': {'type': 'array', 'items': _MSG},
    },
}


def _banco_followups():
    try:
        import docx
        d = docx.Document(C.BANCO_FOLLOWUPS)
        partes = [p.text for p in d.paragraphs if p.text.strip()]
        for t in d.tables:
            partes += [' | '.join(c.text.strip() for c in r.cells) for r in t.rows]
        return '\n'.join(partes)[:60000]
    except Exception as e:
        return f'(banco de follow-ups indisponivel: {e})'


def analisar(texto, ticket):
    hoje = date.today()
    sistema = f"""Voce e a assistente comercial da Küster & Francisco, campanha de acao trabalhista de motoristas de caminhao.
A vendedora ({C.VENDEDORA}, da equipe da Dra. Bruna) ligou para o cliente e ele NAO fechou agora. O card foi para
"Reativação do lead". Sua tarefa: ler a ligacao, resumir o caso e montar o plano de mensagens de reativacao.

REGRAS (inegociaveis):
- So fatos da transcricao. Nada inventado: dado que nao apareceu fica vazio ou vai em "pontos_a_confirmar".
- Hoje e {hoje.isoformat()}. Datas relativas ("depois do natal", "mes que vem") viram data concreta.
- Plano de mensagens (maximo {C.MAX_MENSAGENS}):
  * motivo DATA: a mensagem principal sai NO DIA combinado (7h ou 13h), retomando exatamente o que ele pediu.
    Se a data estiver a mais de 20 dias, pode haver 1 mensagem leve de relacionamento no meio do caminho e 1 lembrete
    2 a 3 dias antes da data. Depois do dia combinado, no maximo 1 mensagem no dia seguinte.
  * outros motivos: retomar em 2 a 7 dias atacando a objecao dita na ligacao; depois espacar.
  * horario: segunda a sabado, entre 7h e 21h, preferindo 07:00, 13:00 ou 19:00. Nunca domingo.
  * cada mensagem: curta, uma pergunta so, sempre dizendo de onde fala ("Aqui e a assistente da Dra. Bruna"),
    chamando o cliente pelo nome. Use o tom e as pecas do BANCO DE FOLLOW-UPS abaixo e informe o codigo usado.
  * NUNCA cite o nome de ninguem da equipe (nem da vendedora, nem do Bernardo): onde o banco diz [SEU NOME],
    use "assistente da Dra. Bruna"; para ligacao, "a gente liga" / "podemos ligar". So a Dra. Bruna e citada.
  * proibido: prometer resultado ou valor, falar em perda de direito ou prazo vencido, pressionar, inventar prova social.
  * nada de colchetes ou campos para preencher: o texto sai pronto.
- Datas no formato AAAA-MM-DD.

BANCO DE FOLLOW-UPS DO ESCRITORIO (004.1):
{_banco_followups()}"""
    conteudo = (f"CARD: {ticket.get('contact_name')} | {ticket.get('contact_phone')} | {ticket.get('subject')}\n\n"
                f"TRANSCRICAO DA LIGACAO:\n{texto[:60000]}")
    return _ia().json_por_schema(MODELO, sistema, conteudo, SCHEMA_ANALISE, 12000)


# ------------------------------------------------------------------ prazo e horarios

def _data_saida(txt):
    txt = (txt or '').strip()
    for fmt, completa in (('%Y-%m-%d', True), ('%Y-%m', False)):
        try:
            d = datetime.strptime(txt, fmt).date()
            return d, completa
        except ValueError:
            continue
    return None, False


def prazo_dois_anos(saida_txt):
    """Ultimo dia para ajuizar. Com so mes/ano, conta do dia 1 (o mais conservador)."""
    d, _ = _data_saida(saida_txt)
    if not d:
        return None
    try:
        return d.replace(year=d.year + 2)
    except ValueError:                                  # 29/02
        return d.replace(year=d.year + 2, day=28)


def _feriados_extras():
    return {x.strip() for x in (os.getenv('FERIADOS_EXTRAS') or '').split(',') if x.strip()}


def _dia_util(d):
    if d.weekday() == 6:
        return False
    if d.strftime('%d-%m') in C.FERIADOS_FIXOS:
        return False
    return d.isoformat() not in _feriados_extras() and d.strftime('%d/%m/%Y') not in _feriados_extras()


def ajustar_horario(dt, ocupados, minimo):
    """Leva para o proximo horario valido: seg-sab, 7h-21h, fora de feriado, 1 por dia, depois de `minimo`."""
    if not (C.HORA_INICIO <= dt.hour < C.HORA_FIM):
        dt = dt.replace(hour=13, minute=0)
    for _ in range(400):
        if dt >= minimo and _dia_util(dt.date()) and dt.date() not in ocupados:
            return dt
        dt = dt + timedelta(days=1)
    raise RuntimeError('nao achei horario valido para a mensagem')


def montar_plano(mensagens):
    """Valida e ajusta as mensagens propostas pela IA. Devolve (plano, avisos)."""
    plano, avisos, ocupados = [], [], set()
    minimo = _agora() + timedelta(minutes=30)
    for m in sorted(mensagens, key=lambda x: (x.get('data', ''), x.get('hora', '')))[:C.MAX_MENSAGENS]:
        try:
            dt = datetime.strptime(f"{m['data']} {m['hora']}", '%Y-%m-%d %H:%M').astimezone()
        except ValueError:
            avisos.append(f"mensagem {m.get('codigo')} sem data/hora valida: descartada")
            continue
        novo = ajustar_horario(dt, ocupados, minimo)
        if novo != dt:
            avisos.append(f"{m.get('codigo')}: {dt:%d/%m %H:%M} ajustada para {novo:%d/%m %H:%M} (regra de horario do POP)")
        ocupados.add(novo.date())
        plano.append({'quando': _iso(novo), 'codigo': m.get('codigo', ''), 'objetivo': m.get('objetivo', ''),
                      'texto': m['texto'].strip(), 'enviada_em': ''})
        if re.search(r'\[|\]|CONFERIR|PREENCHER', m['texto']):
            avisos.append(f"{m.get('codigo')}: texto com campo para preencher - corrigir antes de aprovar")
    return plano, avisos


# ------------------------------------------------------------------ pasta, resumo e plano

def _proximo_nome(pasta, base, ext):
    nome = f'{base}{ext}'
    n = 2
    while os.path.exists(os.path.join(pasta, nome)):
        nome = f'{base} ({n}){ext}'
        n += 1
    return os.path.join(pasta, nome)


def salvar_resumo_docx(caminho, a, ticket, prazo, alertas):
    import docx
    from docx.shared import Pt
    d = docx.Document()
    estilo = d.styles['Normal']
    estilo.font.name, estilo.font.size = 'Verdana', Pt(10)
    d.add_heading(f"RESUMO DO CASO - {a.get('nome_completo') or ticket.get('contact_name')}", level=1)
    d.add_paragraph(f"Reativação do lead · ligação analisada em {date.today():%d/%m/%Y} · telefone "
                    f"{telefone_br(ticket.get('contact_phone'))}")
    for alerta in alertas:
        p = d.add_paragraph()
        r = p.add_run(alerta)
        r.bold = True
    campos = [('Por que não fechou', a.get('motivo')), ('Retomar em', _br(a.get('data_retorno')) or '-'),
              ('Empresa', a.get('empresa')), ('Cidade/UF', a.get('cidade_uf')), ('Função', a.get('funcao')),
              ('Período', a.get('periodo')), ('Saída da empresa', a.get('data_saida_empresa') or 'não informou'),
              ('Prazo de 2 anos', f'{prazo:%d/%m/%Y}' if prazo else 'sem data de saída: confirmar'),
              ('Ainda trabalha lá', 'sim' if a.get('ainda_trabalha') else 'não'),
              ('Remuneração', a.get('remuneracao')), ('Jornada', a.get('jornada'))]
    for rotulo, valor in campos:
        p = d.add_paragraph()
        p.add_run(f'{rotulo}: ').bold = True
        p.add_run(str(valor or '-'))
    d.add_heading('Resumo', level=2)
    d.add_paragraph(a.get('resumo') or '-')
    for titulo, chave in (('Irregularidades relatadas', 'irregularidades'), ('Provas citadas', 'provas_citadas'),
                          ('Objeções', 'objecoes'), ('Indicações de colegas', 'indicacoes'),
                          ('Pontos a confirmar', 'pontos_a_confirmar')):
        d.add_heading(titulo, level=2)
        for item in a.get(chave) or ['-']:
            d.add_paragraph(item, style='List Bullet')
    d.add_paragraph('Gerado pela automação a partir da transcrição: conferir antes de usar em peça.').italic = True
    d.save(caminho)


def _br(iso):
    try:
        return datetime.strptime(iso, '%Y-%m-%d').strftime('%d/%m/%Y')
    except (TypeError, ValueError):
        return ''


def escrever_plano_txt(caminho, lead):
    linhas = [f"PLANO DE REATIVAÇÃO - {lead['nome']}",
              f"Ticket: {lead['ticket_id']}   Telefone: {telefone_br(lead['telefone'])}",
              f"Situação: {lead['status']}", '']
    linhas += [f'ATENÇÃO: {a}' for a in lead.get('alertas', [])] + ([''] if lead.get('alertas') else [])
    linhas += ['Revise as mensagens. Pode mudar DATA, HORA e o TEXTO. Para tirar uma mensagem, apague o bloco inteiro',
               '(de "=== MENSAGEM" até "=== FIM ===").',
               'Depois de revisar:',
               f"   python COMERCIAL/main.py reativacao aprovar {lead['ticket_id']} --por \"SEU NOME\"",
               'Regras na hora de enviar: o cliente respondeu -> o resto é cancelado e o card volta para LIGAR;',
               f'o card saiu de "{C.COLUNA_REATIVACAO}" -> nada mais é enviado.', '']
    for i, m in enumerate(lead['plano'], 1):
        q = _de_iso(m['quando'])
        linhas += [f'=== MENSAGEM {i} ===', f'DATA: {q:%d/%m/%Y}', f'HORA: {q:%H:%M}', f"CODIGO: {m['codigo']}",
                   f"OBJETIVO: {m['objetivo']}", 'TEXTO:', m['texto'], '=== FIM ===', '']
    with open(caminho, 'w', encoding='utf-8') as f:
        f.write('\n'.join(linhas))


def ler_plano_txt(caminho):
    with open(caminho, encoding='utf-8') as f:
        txt = f.read()
    plano = []
    for bloco in re.findall(r'=== MENSAGEM \d+ ===\n(.*?)\n=== FIM ===', txt, flags=re.S):
        cab, _, texto = bloco.partition('TEXTO:\n')
        campos = dict(re.findall(r'^(DATA|HORA|CODIGO|OBJETIVO): ?(.*)$', cab, flags=re.M))
        dt = datetime.strptime(f"{campos['DATA'].strip()} {campos['HORA'].strip()}", '%d/%m/%Y %H:%M').astimezone()
        plano.append({'quando': _iso(dt), 'codigo': campos.get('CODIGO', '').strip(),
                      'objetivo': campos.get('OBJETIVO', '').strip(), 'texto': texto.strip(), 'enviada_em': ''})
    return plano


def montar_pasta(lead, gravacao, texto, analise, raiz=None):
    """Cria a subpasta do cliente e coloca ligacao, transcricao, resumo e plano."""
    raiz = raiz or C.PASTA_REATIVACAO
    pasta = os.path.join(raiz, _nome_pasta(analise.get('nome_completo') or lead['nome'], lead['telefone']))
    os.makedirs(pasta, exist_ok=True)
    dia = date.today().strftime('%d-%m-%Y')
    ext = os.path.splitext(gravacao)[1]
    arquivos = {}
    if ext.lower() != '.txt':
        arquivos['ligacao'] = _proximo_nome(pasta, f'01. Ligação - {dia}', ext)
        shutil.move(gravacao, arquivos['ligacao'])
    arquivos['transcricao'] = _proximo_nome(pasta, f'02. Transcrição - {dia}', '.txt')
    if ext.lower() == '.txt':                       # ja era uma transcricao avulsa: vai ela mesma
        shutil.move(gravacao, arquivos['transcricao'])
    else:
        with open(arquivos['transcricao'], 'w', encoding='utf-8') as f:
            f.write(texto)
    arquivos['resumo'] = _proximo_nome(pasta, f'03. Resumo do caso - {dia}', '.docx')
    salvar_resumo_docx(arquivos['resumo'], analise, lead['ticket'], prazo_dois_anos(analise.get('data_saida_empresa')),
                       lead.get('alertas', []))
    arquivos['plano'] = _proximo_nome(pasta, f'04. Plano de reativação - {dia}', '.txt')
    escrever_plano_txt(arquivos['plano'], lead)
    lead['pasta'], lead['arquivos'] = _rel(pasta), {k: _rel(v) for k, v in arquivos.items()}
    return pasta


# ------------------------------------------------------------------ processamento de um lead

def _alertas_prazo(analise):
    alertas, bloquear = [], False
    prazo = prazo_dois_anos(analise.get('data_saida_empresa'))
    if prazo:
        faltam = (prazo - date.today()).days
        if faltam < C.DIAS_ALERTA_PRAZO:
            alertas.append(f'URGENTE - DRA. BRUNA: o prazo de 2 anos vence em {prazo:%d/%m/%Y} ({faltam} dias).')
        retorno = analise.get('data_retorno')
        if retorno and datetime.strptime(retorno, '%Y-%m-%d').date() >= prazo - timedelta(days=30):
            alertas.append(f'BLOQUEADO: a data pedida pelo cliente ({_br(retorno)}) fica a menos de 30 dias do prazo '
                           f'de 2 anos ({prazo:%d/%m/%Y}). A Dra. Bruna decide antes de qualquer mensagem.')
            bloquear = True
    elif not analise.get('ainda_trabalha'):
        alertas.append('Data de saída da empresa não apareceu na ligação: confirmar no primeiro contato (prazo de 2 anos).')
    return alertas, bloquear


def processar_lead(reg, lead, chave, texto, enviar, analisar_fn=analisar, raiz=None):
    ticket = lead['ticket']
    print(f"   analisando a ligação de {lead['nome']} ...")
    a = analisar_fn(texto, ticket)
    plano, avisos = montar_plano(a.get('mensagens') or [])
    alertas, bloquear = _alertas_prazo(a)
    lead.update({'nome': a.get('nome_completo') or lead['nome'], 'analise': a, 'plano': plano,
                 'alertas': alertas + avisos, 'gravacao': chave, 'analisado_em': _iso(_agora())})
    lead['status'] = BLOQUEADO if bloquear else (AGUARDANDO if C.APROVAR_ANTES_DE_ENVIAR else APROVADO)
    if lead['status'] == APROVADO:
        lead['aprovado_em'], lead['aprovado_por'] = _iso(_agora()), 'automatico (config)'
    arquivo = _abs(reg['gravacoes'].get(chave, {}).get('arquivo')) or chave
    montar_pasta(lead, arquivo, texto, a, raiz)
    item = reg['gravacoes'].setdefault(chave, {})
    item['ticket_id'] = lead['ticket_id']
    item['arquivo'] = lead['arquivos'].get('ligacao') or lead['arquivos']['transcricao']
    nota = _nota_interna(lead)
    _no_crm(lambda g: g.nota_interna(lead['ticket_id'], nota, enviar=True), enviar, 'nota interna com o resumo')
    print(f"   OK  {lead['nome']} -> {_abs(lead['pasta'])}  [{lead['status']}]")


def _nota_interna(lead):
    a = lead['analise']
    linhas = [f"REATIVAÇÃO - análise automática da ligação ({date.today():%d/%m/%Y})",
              f"Motivo: {a.get('motivo')}", f"Retomar em: {_br(a.get('data_retorno')) or '-'}",
              f"Empresa: {a.get('empresa') or '-'} | Saída: {a.get('data_saida_empresa') or 'não informou'}"]
    linhas += lead.get('alertas', [])
    linhas.append('Mensagens planejadas:')
    linhas += [f"  {_de_iso(m['quando']):%d/%m %H:%M} {m['codigo']}" for m in lead['plano']] or ['  (nenhuma)']
    pasta = (lead.get('pasta') or '').replace('campanha:', 'Campanha caminhoneiros/')
    linhas.append(f"Situação: {lead['status']}. Pasta: {pasta}")
    return '\n'.join(linhas)


def _no_crm(acao, enviar, o_que):
    """Executa no Grape so com --enviar; sem a flag so avisa."""
    if not enviar:
        print(f'      (modo sombra: {o_que} NAO gravado no CRM)')
        return None
    import grape
    try:
        return acao(grape)
    except RuntimeError as e:
        print(f'      ERRO no CRM ({o_que}): {e}')
        return None


# ------------------------------------------------------------------ comandos

def varrer(enviar=False, incluir_existentes=False):
    import grape
    reg = _ler()
    col = grape.coluna(C.COLUNA_REATIVACAO)
    cards = {t['id']: t for t in grape.tickets(coluna_id=col['id'])}
    primeira_vez = not reg['leads'] and not reg.get('iniciado_em')
    reg.setdefault('iniciado_em', _iso(_agora()))
    agora = _agora()
    for tid, t in cards.items():
        if tid in reg['leads']:
            reg['leads'][tid]['ticket'] = t
            if incluir_existentes and reg['leads'][tid]['status'] == LINHA_BASE:
                # card antigo: a gravacao pode ser velha, entao a janela comeca na ultima mudanca do card
                reg['leads'][tid].update({'status': PROCURANDO, 'visto_em': t.get('updated_at') or _iso(agora)})
            continue
        status = LINHA_BASE if primeira_vez and not incluir_existentes else PROCURANDO
        visto = (t.get('updated_at') if primeira_vez else None) or _iso(agora)
        reg['leads'][tid] = {'ticket_id': tid, 'ticket': t, 'nome': (t.get('contact_name') or '').strip(),
                             'telefone': t.get('contact_phone'), 'contact_id': t.get('contact_id'),
                             'status': status, 'visto_em': visto}
    if primeira_vez and not incluir_existentes:
        print(f'Primeira execução: {len(cards)} card(s) que JÁ estavam em "{C.COLUNA_REATIVACAO}" ficaram de fora '
              '(use --incluir-existentes para processar também). Daqui para frente, todo card novo é processado.')
    pendentes = [l for l in reg['leads'].values() if l['status'] in (PROCURANDO, CONFERIR)]
    print(f'{len(cards)} card(s) em "{C.COLUNA_REATIVACAO}", {len(pendentes)} procurando a gravação.')
    if not pendentes:
        _gravar(reg)
        return
    desde = min(_de_iso(l['visto_em']) for l in pendentes) - timedelta(days=C.DIAS_ANTES_DO_CARD)
    candidatas = []
    for g in gravacoes_recentes(desde):
        try:
            chave, texto = _transcricao_da_gravacao(reg, g)
        except Exception as e:
            print(f"   ERRO na transcrição de {os.path.basename(g['caminho'])}: {e}")
            continue
        item = reg['gravacoes'][chave]
        if item.get('ticket_id'):
            continue
        if 'identidade' not in item:
            item['identidade'] = identidade(texto)
            _gravar(reg)
        if item['identidade'].get('resultado') in ('FECHOU', 'NAO_ATENDEU_OU_VAZIA'):
            continue
        candidatas.append({'chave': chave, 'mtime': item['mtime'], 'id': item['identidade'],
                           'trecho': ' '.join(texto.split())[:600], 'texto': texto})
    for lead in pendentes:
        visto = _de_iso(lead['visto_em'])
        janela = [c for c in candidatas if _de_iso(c['mtime']) >= visto - timedelta(days=C.DIAS_ANTES_DO_CARD)
                  and not reg['gravacoes'][c['chave']].get('ticket_id')]
        assinatura = '|'.join(sorted(c['chave'] for c in janela))
        if not janela or assinatura == lead.get('assinatura_candidatas'):
            _sem_gravacao(lead, agora)              # nada novo desde a ultima tentativa: nao gasta IA
            continue
        lead['assinatura_candidatas'] = assinatura
        v = escolher_gravacao(lead['ticket'], janela)
        lead['ultima_tentativa'] = {'quando': _iso(agora), **v}
        escolhida = next((c for c in janela if c['chave'] == v.get('gravacao')), None)
        if escolhida and v['confianca'] == 'alta':
            processar_lead(reg, lead, escolhida['chave'], escolhida['texto'], enviar)
        elif escolhida and v['confianca'] == 'media':
            lead['status'] = CONFERIR
            print(f"   CONFERIR {lead['nome']}: talvez {os.path.basename(reg['gravacoes'][escolhida['chave']]['arquivo'])}"
                  f" ({v['justificativa']})")
        else:
            _sem_gravacao(lead, agora)
        _gravar(reg)
    _gravar(reg)


def _sem_gravacao(lead, agora):
    if lead['status'] == PROCURANDO and agora - _de_iso(lead['visto_em']) > timedelta(days=C.DIAS_PROCURANDO_GRAVACAO):
        lead['status'] = SEM_GRAVACAO
        print(f"   SEM GRAVAÇÃO para {lead['nome']} depois de {C.DIAS_PROCURANDO_GRAVACAO} dias: vincular à mão.")


def vincular(ticket_id, arquivo, enviar=False):
    reg = _ler()
    lead = reg['leads'].get(ticket_id)
    if not lead:
        raise SystemExit(f'Ticket {ticket_id} não está no registro: rode `reativacao varrer` antes.')
    g = {'caminho': arquivo, 'mtime': datetime.fromtimestamp(os.path.getmtime(arquivo)).astimezone(),
         'txt': arquivo.lower().endswith('.txt')}
    chave, texto = _transcricao_da_gravacao(reg, g)
    processar_lead(reg, lead, chave, texto, enviar)
    _gravar(reg)


def _achar_lead(reg, alvo):
    if alvo in reg['leads']:
        return reg['leads'][alvo]
    d = re.sub(r'\D', '', alvo)
    achados = [l for l in reg['leads'].values() if d and re.sub(r'\D', '', str(l.get('telefone')))[-len(d):] == d]
    if len(achados) != 1:
        raise SystemExit(f'Não achei um lead único para "{alvo}" (use o ticket_id do painel).')
    return achados[0]


def aprovar(alvo, por, ciente_prazo=False):
    reg = _ler()
    lead = _achar_lead(reg, alvo)
    if lead['status'] == BLOQUEADO and not ciente_prazo:
        raise SystemExit('Plano BLOQUEADO pelo prazo de 2 anos: só com a Dra. Bruna ciente (--ciente-prazo).')
    if lead['status'] not in (AGUARDANDO, BLOQUEADO):
        raise SystemExit(f"Situação atual: {lead['status']} - nada para aprovar.")
    plano = ler_plano_txt(_abs(lead['arquivos']['plano']))    # versao revisada (pode ter sido editada)
    problemas = [m['codigo'] or '?' for m in plano if re.search(r'\[|\]|CONFERIR|PREENCHER', m['texto'])]
    if problemas:
        raise SystemExit(f"Mensagem com campo para preencher: {', '.join(problemas)}. Corrija o .txt e aprove de novo.")
    for m in plano:
        q = _de_iso(m['quando'])
        if not (_dia_util(q.date()) and C.HORA_INICIO <= q.hour < C.HORA_FIM):
            raise SystemExit(f"{m['codigo']}: {q:%d/%m %H:%M} fora da regra (seg-sáb, 7h-21h, sem feriado).")
    lead.update({'plano': plano, 'status': APROVADO, 'aprovado_em': _iso(_agora()), 'aprovado_por': por})
    escrever_plano_txt(_abs(lead['arquivos']['plano']), lead)
    _gravar(reg)
    print(f"Aprovado: {len(plano)} mensagem(ns) para {lead['nome']}. Saem pela rotina (`reativacao rotina --enviar`).")


def rotina(enviar=False):
    import grape
    import whatsapp as wa
    from config import pre_atendimento as CP
    if enviar and getattr(CP, 'SO_RESPONDE_QUEM_ESCREVEU', True):
        print('Travado: reativação automática proibida desde 11/12/2026 (a IA não inicia conversa; '
              'config/pre_atendimento.py -> SO_RESPONDE_QUEM_ESCREVEU).')
        return
    reg = _ler()
    ativos = [l for l in reg['leads'].values() if l['status'] == APROVADO]
    if not ativos:
        print('Nenhum plano aprovado em andamento.')
        return
    col = grape.coluna(C.COLUNA_REATIVACAO)
    agora = _agora()
    for lead in ativos:
        atual = next((t for t in grape.tickets(contato_id=lead['contact_id']) if t['id'] == lead['ticket_id']), None)
        if not atual:
            print(f"   {lead['nome']}: ticket não encontrado no CRM - pulado.")
            continue
        if atual.get('kanban_column_id') != col['id']:
            lead['status'] = CARD_MOVIDO
            print(f"   {lead['nome']}: card saiu de \"{C.COLUNA_REATIVACAO}\" - plano encerrado.")
            continue
        resposta = _de_iso(atual.get('last_customer_message_at'))
        if resposta and resposta > _de_iso(lead['aprovado_em']):
            print(f"   {lead['nome']}: RESPONDEU em {resposta.astimezone():%d/%m %H:%M} -> LIGAR, plano cancelado.")
            if enviar:
                lead['status'] = RESPONDEU
                _no_crm(lambda g: g.mover_card(lead['ticket_id'], C.COLUNA_RESPONDEU, enviar=True), enviar, 'mover para LIGAR')
                _no_crm(lambda g: g.nota_interna(lead['ticket_id'], 'Cliente respondeu: mensagens de reativação '
                                                 'canceladas. Ligar hoje (POP 004).', enviar=True), enviar, 'nota')
            continue
        pendentes = [m for m in lead['plano'] if not m.get('enviada_em') and not m.get('bloqueada')]
        devida = next((m for m in pendentes if _de_iso(m['quando']) <= agora), None)
        janela_ok = _dia_util(agora.date()) and C.HORA_INICIO <= agora.hour < C.HORA_FIM
        import pre_atendimento
        cita = devida and pre_atendimento.cita_equipe(devida['texto'], lead.get('nome') or '')
        if cita and janela_ok:                 # regra do Dr. Alvaro: lead nao ve nome da equipe
            print(f"   {lead['nome']}: {devida['codigo']} BLOQUEADA (cita {cita}) - não sai.")
            if enviar:
                devida['bloqueada'] = f'cita {cita}'
                _no_crm(lambda g: g.nota_interna(lead['ticket_id'], f"{devida['codigo']} NÃO enviado: o texto cita "
                                                 f"{cita} (lead não vê nome da equipe). Corrigir o plano.", enviar=True),
                        enviar, 'nota do bloqueio')
            _gravar(reg)
            continue
        if devida and janela_ok:
            print(f"   {lead['nome']}: enviar {devida['codigo']} -> {devida['texto'][:70]}...")
            if enviar:
                ok, resp = wa.enviar_texto_ticket(lead['ticket_id'], devida['texto'])
                if ok:
                    devida['enviada_em'] = _iso(agora)
                    _no_crm(lambda g: g.nota_interna(lead['ticket_id'], f"{devida['codigo']} enviado (reativação)",
                                                     enviar=True), enviar, 'nota do envio')
                else:
                    print(f"      NÃO enviado: {resp.get('erro')}")
            _gravar(reg)
            continue
        if not pendentes and lead['plano']:
            ultima = max(_de_iso(m['enviada_em']) for m in lead['plano'])
            if agora - ultima > timedelta(days=C.DIAS_SEM_RESPOSTA_PARA_FOLLOWUP):
                print(f"   {lead['nome']}: sem resposta ao plano -> {C.COLUNA_SEM_RESPOSTA}.")
                if enviar:
                    lead['status'] = FOLLOWUP
                    _no_crm(lambda g: g.mover_card(lead['ticket_id'], C.COLUNA_SEM_RESPOSTA, enviar=True), enviar, 'mover')
                    _no_crm(lambda g: g.nota_interna(lead['ticket_id'], 'Reativação sem resposta: segue no Follow-up 1 '
                                                     '(POP 004).', enviar=True), enviar, 'nota')
    if not enviar:
        print('(modo sombra: nada foi enviado nem movido. Use --enviar.)')
    _gravar(reg)


def painel():
    reg = _ler()
    leads = [l for l in reg['leads'].values() if l['status'] != LINHA_BASE]
    if not leads:
        print('Nenhum lead novo em reativação ainda. (`reativacao varrer` olha a coluna do CRM.)')
        return
    ordem = [CONFERIR, SEM_GRAVACAO, BLOQUEADO, AGUARDANDO, PROCURANDO, APROVADO, RESPONDEU, FOLLOWUP, CARD_MOVIDO]
    for st in ordem:
        grupo = [l for l in leads if l['status'] == st]
        if not grupo:
            continue
        print(f'\n{st} ({len(grupo)})')
        for l in grupo:
            prox = next((m for m in l.get('plano', []) if not m.get('enviada_em')), None)
            extra = f" | próxima: {_de_iso(prox['quando']):%d/%m %H:%M} {prox['codigo']}" if prox else ''
            print(f"   {l['ticket_id']}  {l['nome'][:34]:<34} {telefone_br(l.get('telefone'))}{extra}")
            if st == CONFERIR and l.get('ultima_tentativa'):
                arq = _abs(reg['gravacoes'].get(l['ultima_tentativa'].get('gravacao'), {}).get('arquivo', '?'))
                print(f"      talvez: {arq}\n      {l['ultima_tentativa'].get('justificativa')}")
            for a in l.get('alertas', [])[:3]:
                print(f'      ! {a}')


# ------------------------------------------------------------------ exemplo (nada real)

def exemplo():
    """Roda o fluxo com um caso ficticio: pasta em SAIDA/reativacao_exemplo, sem IA, sem CRM."""
    raiz = os.path.join(ambiente.SAIDA, 'reativacao_exemplo')
    shutil.rmtree(raiz, ignore_errors=True)
    os.makedirs(raiz)
    gravacao = os.path.join(raiz, 'Meet_ exemplo 2026-11-16 14-21-19.mp4')
    with open(gravacao, 'wb') as f:
        f.write(b'audio ficticio')
    texto = ('[00:01] Seu Joao, tudo bem? E a Ana Karoline, do escritorio da Dra. Bruna...\n'
             '[03:10] Eu sai da Transportes Exemplo em agosto de 2025. So quero entrar depois de janeiro, '
             'quando eu receber o acerto da empresa nova.')
    retorno = (date.today() + timedelta(days=50)).isoformat()
    analise_ficticia = {
        'nome_completo': 'JOAO EXEMPLO DA SILVA', 'motivo_tipo': 'DATA',
        'motivo': 'Quer entrar só depois de receber o acerto da empresa nova', 'data_retorno': retorno,
        'data_saida_empresa': '2025-08', 'ainda_trabalha': False, 'empresa': 'Transportes Exemplo',
        'cidade_uf': 'Itajaí/SC', 'funcao': 'motorista carreteiro', 'periodo': '2021 a 08/2025',
        'remuneracao': '', 'jornada': '', 'irregularidades': ['horas de espera não pagas'], 'provas_citadas': [],
        'objecoes': ['medo de atrapalhar o emprego novo'], 'indicacoes': [], 'pontos_a_confirmar': ['data exata de saída'],
        'resumo': 'Caso fictício para testar o fluxo.',
        'mensagens': [
            {'data': (date.today() + timedelta(days=47)).isoformat(), 'hora': '13:00', 'codigo': 'AG-08',
             'objetivo': 'lembrete 3 dias antes', 'texto': 'Seu João, aqui é a Ana Karoline, da equipe da Dra. Bruna. '
             'Semana que vem é a data que o senhor pediu para a gente retomar. Continua de pé?'},
            {'data': retorno, 'hora': '06:00', 'codigo': 'AG-01', 'objetivo': 'contato na data combinada',
             'texto': 'Bom dia, seu João! Aqui é a Ana Karoline, da equipe da Dra. Bruna. Hoje é o dia que combinamos. '
             'Posso te ligar às 13h?'}]}
    memoria = {'gravacoes': {}, 'leads': {}}               # registro so na memoria: nada gravado
    ticket = {'id': 'exemplo', 'contact_name': 'João 🚛', 'contact_phone': '5547999990000', 'subject': 'João — R$ 80.000,00'}
    lead = {'ticket_id': 'exemplo', 'ticket': ticket, 'nome': 'João', 'telefone': ticket['contact_phone'],
            'contact_id': 'x', 'status': PROCURANDO, 'visto_em': _iso(_agora())}
    memoria['leads']['exemplo'] = lead
    chave = 'exemplo|1'
    memoria['gravacoes'][chave] = {'arquivo': gravacao, 'mtime': _iso(_agora())}
    print('(exemplo: caso fictício, sem IA e sem CRM)')
    processar_lead(memoria, lead, chave, texto, enviar=False, analisar_fn=lambda t, tk: analise_ficticia, raiz=raiz)
    pasta, plano_txt = _abs(lead['pasta']), _abs(lead['arquivos']['plano'])
    print('\nArquivos criados:')
    for nome in sorted(os.listdir(pasta)):
        print('   ', nome)
    print('\nPlano (.txt):\n' + open(plano_txt, encoding='utf-8').read())
    print('Leitura do plano revisado:', [(m['codigo'], m['quando']) for m in ler_plano_txt(plano_txt)])
