"""
E-mail de conversa sobre processo -> tarefa no ADVBOX para o responsavel pelo card.

Pedido do Dr. Alvaro (16/12/2026): sempre que chegar na caixa do escritorio
(advkusterfrancisco@gmail.com) conversa por e-mail sobre um caso - proposta de acordo, pericia,
contato de advogado da outra parte, perito, cliente, cartorio etc. - criar tarefa no ADVBOX para o
advogado responsavel pelo card, avisando que tem e-mail para ler.
  - FICAM DE FORA: comunicacao de prazo / intimacao / movimentacao dos tribunais (eproc, PJe, DJEN,
    push) e deposito judicial (esse ja tem a rotina propria: depositos_judiciais.py)
  - tipo INFORMACAO, importante (nao urgente), para o dia, remetente Dr. Alvaro, prazo fatal vazio
  - uma tarefa por conversa (thread) por dia; o mesmo e-mail citando dois processos do mesmo
    responsavel vira UMA tarefa, no primeiro card, com "Vale tambem para o proc. ..."
  - sem numero de processo: tenta o card pelo nome das partes; se nao der um responsavel so,
    tarefa para o Dr. Alvaro no card interno (PROCESSO_INTERNO_DEPOSITOS em config/equipe.py)
  - nunca repete: controle por id da mensagem + conferencia no card (tarefa "Tem e-mail para ler"
    criada no dia)

Leitura do Gmail, SOMENTE LEITURA, igual a dos depositos: Claude Code sem tela (`claude -p`) com o
conector Gmail do claude.ai, liberado so para buscar e abrir mensagem. O Claude le, separa o que e
conversa de caso e copia numero de processo / partes; card, responsavel e tarefa sao decididos aqui.

Uso:
  python CONTROLADORIA/main.py emails                  so mostra o que faria
  python CONTROLADORIA/main.py emails --criar-tarefas  cria as tarefas no ADVBOX
  python CONTROLADORIA/main.py emails --dias 5         olha os e-mails dos ultimos 5 dias
"""
import json
import os
import re
import sys
from datetime import date, datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

from config.equipe import CARGOS  # noqa: E402

PREFIXO_TAREFA = 'Tem e-mail para ler neste caso'
TIPO_TAREFA = 'INFORMAÇÃO'

# Remetentes automaticos que nunca sao "conversa": avisos de prazo/intimacao dos tribunais e o
# aviso de deposito (rotina propria). O Claude ainda descarta os que escaparem deste filtro.
FORA_DA_BUSCA = [
    'noreply@tjsc.jus.br', 'sidejud.noreply@tjsc.jus.br',
    'no-reply', 'noreply', 'nao-responda', 'naoresponda', 'nao_responda',
]

CNJ = re.compile(r'\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}')
FASES_FORA = ('ARQUIVADO', 'ENCERRADO')
CONTROLE = os.path.join(ambiente.SAIDA, 'controladoria', 'emails', 'processados.json')

PROMPT_CLAUDE = (
    'Use apenas as ferramentas do Gmail. Busque com search_threads (pageSize 50, e a pagina seguinte '
    'se houver) a query: {query}. Para cada mensagem encontrada, chame get_message (PLAIN_TEXT) e '
    'classifique:\n'
    '- "caso": conversa de pessoa sobre um processo ou caso do escritorio (proposta de acordo, pericia, '
    'perito, advogado da outra parte, cliente, cartorio, oficial de justica, vara pedindo algo por e-mail, '
    'envio de documento, calculo etc.);\n'
    '- "tribunal": aviso automatico de prazo, intimacao, citacao, movimentacao processual, push, DJEN;\n'
    '- "deposito": aviso de deposito, alvara, transferencia ou levantamento judicial;\n'
    '- "outro": propaganda, boleto, newsletter, sistema, banco, rede social, assunto sem processo.\n'
    'Responda SOMENTE com um JSON valido, sem texto antes ou depois, sem markdown, no formato: '
    '[{{"id": "<id da mensagem>", "thread": "<threadId>", "data": "<campo date>", "assunto": "<subject>", '
    '"remetente": "<nome de quem escreveu, ou o e-mail>", "categoria": "caso|tribunal|deposito|outro", '
    '"processos": ["<todo numero CNJ no formato 0000000-00.0000.0.00.0000 que aparecer no assunto ou no '
    'corpo, inclusive no historico citado>"], "partes": ["<nomes das partes/clientes citados>"], '
    '"resumo": "<do que trata a ultima mensagem, ate 90 caracteres, sem barra invertida>"}}]. '
    'Lista vazia: []. Nao invente numero de processo. Nao faca nenhuma outra acao.'
)


# ------------------------------------------------------------------ e-mail

def emails_pelo_claude(dias):
    import shutil
    import subprocess
    exe = shutil.which('claude') or os.path.join(os.getenv('APPDATA', ''), 'npm', 'claude.cmd')
    fora = ' '.join(f'-from:{r}' for r in FORA_DA_BUSCA)
    query = f'in:inbox newer_than:{dias}d -from:me -category:promotions -category:social {fora}'
    r = subprocess.run(
        [exe, '-p', '--model', 'sonnet', '--output-format', 'text', '--allowedTools',
         'mcp__claude_ai_Gmail__search_threads,mcp__claude_ai_Gmail__get_message'],
        input=PROMPT_CLAUDE.format(query=query), capture_output=True, text=True, encoding='utf-8',
        timeout=1200, cwd=ambiente.RAIZ)
    saida = r.stdout or ''
    ini, fim = saida.find('['), saida.rfind(']')
    if r.returncode != 0 or ini < 0 or fim < ini:
        raise RuntimeError(f'leitura pelo Claude falhou (codigo {r.returncode}): {(saida or r.stderr)[:500]}')
    achados = []
    for m in json.loads(saida[ini:fim + 1]):
        try:
            quando = datetime.fromisoformat(m['data'].replace('Z', '+00:00')).astimezone()
        except Exception:
            quando = datetime.now().astimezone()
        processos = list(dict.fromkeys(n for n in m.get('processos') or [] if CNJ.fullmatch(str(n).strip())))
        achados.append({
            'id': f"gmail:{m['id']}", 'thread': str(m.get('thread') or m['id']),
            'data': quando, 'assunto': m.get('assunto', ''), 'remetente': m.get('remetente', ''),
            'categoria': (m.get('categoria') or '').lower(), 'processos': processos,
            'partes': [p for p in m.get('partes') or [] if isinstance(p, str) and len(p.strip()) > 5],
            'resumo': m.get('resumo', ''),
        })
    return achados


# ------------------------------------------------------------------ controle

def _ler_controle():
    try:
        with open(CONTROLE, encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


def _gravar_controle(ctrl):
    os.makedirs(os.path.dirname(CONTROLE), exist_ok=True)
    with open(CONTROLE, 'w', encoding='utf-8') as f:
        json.dump(ctrl, f, ensure_ascii=False, indent=1)


# ------------------------------------------------------------------ ADVBOX

def _ativos(cards):
    ativos = [p for p in cards if not any(f in (p.get('stage') or '').upper() for f in FASES_FORA)]
    return ativos or cards


def cards_do_processo(numero):
    from advbox_integration import buscar_processo
    so_dig = re.sub(r'\D', '', numero)
    return _ativos([p for p in buscar_processo(numero_processo=numero) or []
                    if re.sub(r'\D', '', p.get('process_number') or '') == so_dig])


def cards_pelas_partes(partes):
    from advbox_integration import buscar_processo
    achados = {}
    for nome in partes[:4]:
        for p in _ativos(buscar_processo(nome=nome.strip()) or []):
            achados[p['id']] = p
    return list(achados.values())


def ja_avisado_hoje(lawsuit_id):
    from advbox_integration import listar_tarefas
    hoje = date.today().isoformat()
    r = listar_tarefas(lawsuit_id=lawsuit_id)
    for t in (r if isinstance(r, list) else (r or {}).get('data', [])):
        if (t.get('notes') or '').strip().startswith(PREFIXO_TAREFA) and (t.get('created_at') or '')[:10] >= hoje:
            return True
    return False


def _limpo(s, n):
    s = re.sub(r'\s+', ' ', str(s or '').replace('\\', ' ')).strip()
    return s if len(s) <= n else s[:n - 3].rstrip() + '...'


def texto_tarefa(m, outros=()):
    t = f"{PREFIXO_TAREFA}, no e-mail do escritório: {_limpo(m['resumo'] or m['assunto'], 90)} " \
        f"({_limpo(m['remetente'], 40)}, {m['data']:%d/%m})."
    if outros:
        t += ' Vale também para o proc. ' + ', '.join(outros) + '.'
    return t


# ------------------------------------------------------------------ rotina

def _alvos(m, alvaro, interno):
    """Lista de (lawsuit_id, destinatario, texto, rotulo). Agrupa por responsavel: uma tarefa cada."""
    cards = []
    for numero in m['processos']:
        for p in cards_do_processo(numero):
            cards.append((numero, p))
    if not cards and m['partes']:
        cards = [(p.get('process_number') or 's/n', p) for p in cards_pelas_partes(m['partes'])]
        resp = {p.get('responsible_id') for _, p in cards}
        if len(resp) != 1:   # nome achou cards de responsaveis diferentes: nao adivinhar
            cards = []
    if not cards:
        motivo = ('processo ' + ', '.join(m['processos']) + ' fora do ADVBOX') if m['processos'] \
            else 'sem numero de processo / card nao identificado'
        texto = texto_tarefa(m) + f' Card não identificado ({_limpo(m["assunto"], 60)}).'
        return [(interno, alvaro, texto, motivo)]
    por_resp = {}
    for numero, p in cards:
        por_resp.setdefault(p.get('responsible_id') or alvaro, []).append((numero, p))
    alvos = []
    for resp, lista in por_resp.items():
        numero, p = lista[0]
        outros = [n for n, _ in lista[1:] if n != numero]
        alvos.append((p['id'], resp, texto_tarefa(m, list(dict.fromkeys(outros))),
                      f"{numero} card {p['id']} -> {p.get('responsible') or 'Dr. Alvaro'}"))
    return alvos


def executar(criar=False, dias=3):
    print(f'=== E-MAILS SOBRE PROCESSOS (e-mail -> ADVBOX) {datetime.now():%d/%m/%Y %H:%M} ===')
    print('Modo: CRIA TAREFAS' if criar else 'Modo: so mostra (sem --criar-tarefas nada e criado)')
    if not ambiente.tem_credencial('ADVBOX_API_TOKEN'):
        print('Sem ADVBOX_API_TOKEN no config/.env. Nada feito.')
        return 1
    try:
        achados = emails_pelo_claude(dias)
    except Exception as e:
        print(f'ERRO ao ler o Gmail: {e}')
        return 1
    casos = [m for m in achados if m['categoria'] == 'caso']
    print(f'{len(achados)} e-mail(s) lidos nos ultimos {dias} dia(s); {len(casos)} de conversa sobre caso.')

    from advbox_integration import buscar_tipo_tarefa
    from CONTROLADORIA.depositos_judiciais import criar_tarefa
    from config import equipe
    tipo = buscar_tipo_tarefa(TIPO_TAREFA)
    if not tipo:
        print(f'PARADO: tipo de tarefa "{TIPO_TAREFA}" nao encontrado no ADVBOX.')
        return 1
    alvaro = CARGOS['TITULAR']['advbox_id']
    interno = getattr(equipe, 'PROCESSO_INTERNO_DEPOSITOS', '')
    ctrl = _ler_controle()
    hoje = date.today().isoformat()
    erros = 0

    # so a mensagem mais recente de cada conversa ainda nao tratada
    novas = {}
    for m in sorted(casos, key=lambda x: x['data']):
        if m['id'] not in ctrl:
            novas[m['thread']] = m
    tratadas = {m['id']: m for m in casos if m['id'] not in ctrl}

    for thread, m in novas.items():
        print(f"\n- {m['data']:%d/%m %H:%M} | {m['remetente']} | {m['assunto']} | "
              f"processo(s): {', '.join(m['processos']) or 'NAO ACHADO'}")
        feito = True
        if ctrl.get(f'thread:{thread}') == hoje:
            print('   conversa ja avisada hoje')
        else:
            for lawsuit_id, destinatario, texto, rotulo in _alvos(m, alvaro, interno):
                if not lawsuit_id:
                    print(f'   AVISO: {rotulo}; falta PROCESSO_INTERNO_DEPOSITOS em config/equipe.py. Conferir a mao.')
                    feito = False
                    continue
                if ja_avisado_hoje(lawsuit_id):
                    print(f'   ja tem aviso hoje: {rotulo}')
                    continue
                if not criar:
                    print(f'   criaria: {rotulo}\n      "{texto}"')
                    feito = False
                    continue
                ok, pid = criar_tarefa(lawsuit_id, destinatario, tipo, texto)
                print(f"   {'CRIADA' if ok else 'FALHOU'}: {rotulo}" + (f' (tarefa {pid})' if pid else ''))
                if not ok:
                    feito, erros = False, erros + 1
        if feito:
            ctrl[f'thread:{thread}'] = hoje
            for mid, x in tratadas.items():
                if x['thread'] == thread:
                    ctrl[mid] = {'data': x['data'].isoformat(), 'processos': x['processos']}
    if criar:
        _gravar_controle(ctrl)
    return 1 if erros else 0


if __name__ == '__main__':
    import argparse
    sys.path.insert(0, ambiente.RAIZ)
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--criar-tarefas', action='store_true')
    ap.add_argument('--dias', type=int, default=3)
    a = ap.parse_args()
    sys.exit(executar(criar=a.criar_tarefas, dias=a.dias))
