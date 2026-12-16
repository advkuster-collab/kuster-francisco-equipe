"""
E-mail de deposito judicial -> tarefa no ADVBOX para o responsavel pelo card.

Pedido do Dr. Alvaro (10/12/2026): seg a sex as 10h (ou ao ligar o PC), ler a caixa do escritorio
(advkusterfrancisco@gmail.com); para cada e-mail de deposito/levantamento judicial, pegar o
numero do processo, achar o card no ADVBOX e criar tarefa IMPORTANTE (nao urgente) para o
responsavel do card, para o proprio dia, com o texto fixo abaixo.
  - tipo INFORMACAO, remetente Dr. Alvaro, prazo fatal vazio
  - processo que nao esta no ADVBOX: tarefa para o Dr. Alvaro no card configurado em
    config/equipe.py (PROCESSO_INTERNO_DEPOSITOS); sem esse card, so aviso no log
  - nunca cria a mesma tarefa duas vezes: controle por Message-ID + conferencia no proprio
    card (tarefa com o mesmo texto criada a partir do dia do e-mail)
  - ALVARA TRANSFERIDO PARA A CONTA DA KF (e-mail do SIDEJUD com o CNPJ do escritorio, 16/12/2026):
    em vez da tarefa generica, gera o recibo do acerto na pasta do caso e cria a tarefa
    "RECIBO PRONTO, CONFERIR e chamar o cliente" (FINANCEIRO/recibo.py)

Leitura do Gmail, SOMENTE LEITURA (nao marca como lido, nao move, nao apaga):
  - padrao: Claude Code sem tela (`claude -p`) com o conector Gmail do claude.ai, liberado so
    para buscar e abrir mensagem. Roda na maquina do Dr. Alvaro (Agendador do Windows, seg a sex 10h),
    onde o Claude Code esta logado na conta com o conector. Sem senha nenhuma. Fora da VPS (decisao dele).
  - alternativa (VPS): IMAP com GMAIL_DEPOSITOS_USUARIO e GMAIL_DEPOSITOS_SENHA_APP no config/.env.

Uso:
  python CONTROLADORIA/main.py depositos                  so mostra o que faria
  python CONTROLADORIA/main.py depositos --criar-tarefas  cria as tarefas no ADVBOX
  python CONTROLADORIA/main.py depositos --dias 5         olha os e-mails dos ultimos 5 dias
"""
import email
import imaplib
import json
import os
import re
import sys
from datetime import date, datetime, timedelta
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

from config.equipe import CARGOS  # noqa: E402

sys.path.insert(0, os.path.join(ambiente.RAIZ, 'FINANCEIRO'))
import recibo  # noqa: E402  (alvara na conta da KF -> recibo do acerto)

TEXTO_TAREFA = 'Chegou e-mail sobre pagamento neste caso, conferir'
TIPO_TAREFA = 'INFORMAÇÃO'
# Remetentes de aviso de deposito/levantamento judicial. Hoje so o TJSC; outro tribunal: incluir aqui.
REMETENTES = ['sidejud.noreply@tjsc.jus.br']

CNJ = re.compile(r'\b\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\b')
CNJ_ROTULO = re.compile(r'processo\s+CNJ\s*:\s*(\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4})', re.I)
FASES_FORA = ('ARQUIVADO', 'ENCERRADO')

CONTROLE = os.path.join(ambiente.SAIDA, 'controladoria', 'depositos', 'processados.json')


# ------------------------------------------------------------------ e-mail

def _texto_cabecalho(v):
    try:
        return str(make_header(decode_header(v or '')))
    except Exception:
        return v or ''


def _corpo(msg):
    partes = []
    for p in (msg.walk() if msg.is_multipart() else [msg]):
        if p.get_content_maintype() != 'text' or p.get_filename():
            continue
        try:
            t = p.get_payload(decode=True).decode(p.get_content_charset() or 'utf-8', 'replace')
        except Exception:
            continue
        if p.get_content_subtype() == 'html':
            t = re.sub(r'<[^>]+>', ' ', t)
        partes.append(t)
    return '\n'.join(partes)


def _processos_do_texto(corpo):
    return list(dict.fromkeys(CNJ_ROTULO.findall(corpo) or CNJ.findall(corpo)))


PROMPT_CLAUDE = (
    'Use apenas as ferramentas do Gmail. Busque com search_threads (pageSize 50) a query: {query}. '
    'Para cada mensagem encontrada, chame get_message (PLAIN_TEXT). Responda SOMENTE com um JSON valido, '
    'sem texto antes ou depois, sem markdown, no formato: [{{"id": "<id da mensagem>", "data": "<campo date>", '
    '"assunto": "<subject>", "corpo": "<plaintextBody completo, copiado sem alterar nada>"}}]. '
    'Lista vazia: []. Nao faca nenhuma outra acao.'
)


def emails_pelo_claude(dias):
    """Le o Gmail pelo conector do claude.ai (Claude Code sem tela, so as 2 ferramentas de leitura).
    O Claude so copia os e-mails; numero do processo, card e tarefa sao decididos aqui no codigo."""
    import shutil
    import subprocess
    exe = shutil.which('claude') or os.path.join(os.getenv('APPDATA', ''), 'npm', 'claude.cmd')
    query = ' OR '.join(f'from:{r}' for r in REMETENTES)
    query = f'({query}) newer_than:{dias}d'
    r = subprocess.run(
        [exe, '-p', '--model', 'sonnet', '--output-format', 'text', '--allowedTools',
         'mcp__claude_ai_Gmail__search_threads,mcp__claude_ai_Gmail__get_message'],
        input=PROMPT_CLAUDE.format(query=query), capture_output=True, text=True, encoding='utf-8',
        timeout=600, cwd=ambiente.RAIZ)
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
        achados.append({'id': f"gmail:{m['id']}", 'assunto': m.get('assunto', ''), 'data': quando,
                        'processos': _processos_do_texto(m.get('corpo', '')), 'corpo': m.get('corpo', '')})
    return achados


def emails_de_deposito(dias):
    usuario = os.getenv('GMAIL_DEPOSITOS_USUARIO', '').strip()
    senha = os.getenv('GMAIL_DEPOSITOS_SENHA_APP', '').replace(' ', '').strip()
    if not usuario or not senha:
        return emails_pelo_claude(dias)   # padrao: conector do Gmail, sem senha
    desde = (date.today() - timedelta(days=dias)).strftime('%d-%b-%Y')
    achados = []
    with imaplib.IMAP4_SSL('imap.gmail.com') as M:
        M.login(usuario, senha)
        M.select('"[Gmail]/All Mail"', readonly=True) if _tem_all_mail(M) else M.select('INBOX', readonly=True)
        for rem in REMETENTES:
            ok, dados = M.search(None, 'SINCE', desde, 'FROM', f'"{rem}"')
            for num in (dados[0].split() if ok == 'OK' else []):
                ok, partes = M.fetch(num, '(BODY.PEEK[])')   # PEEK: nao marca como lido
                if ok != 'OK':
                    continue
                msg = email.message_from_bytes(partes[0][1])
                corpo = _corpo(msg)
                numeros = _processos_do_texto(corpo)
                try:
                    quando = parsedate_to_datetime(msg['Date']).astimezone()
                except Exception:
                    quando = datetime.now().astimezone()
                achados.append({
                    'id': (msg['Message-ID'] or f'{rem}:{num.decode()}').strip(),
                    'assunto': _texto_cabecalho(msg['Subject']),
                    'data': quando,
                    'processos': numeros,
                    'corpo': corpo,
                })
    return achados


def _tem_all_mail(M):
    ok, caixas = M.list()
    return ok == 'OK' and any(b'\\All' in c for c in caixas or [])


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

def cards_do_processo(numero):
    from advbox_integration import buscar_processo
    cards = [p for p in buscar_processo(numero_processo=numero) or []
             if re.sub(r'\D', '', p.get('process_number') or '') == re.sub(r'\D', '', numero)]
    ativos = [p for p in cards if not any(f in (p.get('stage') or '').upper() for f in FASES_FORA)]
    return ativos or cards


def ja_tem_tarefa(lawsuit_id, desde):
    """True se o card ja tem tarefa com o texto fixo criada a partir do dia do e-mail."""
    from advbox_integration import listar_tarefas
    r = listar_tarefas(lawsuit_id=lawsuit_id)
    for t in (r if isinstance(r, list) else (r or {}).get('data', [])):
        if (t.get('notes') or '').strip() == TEXTO_TAREFA and (t.get('created_at') or '')[:10] >= desde:
            return True
    return False


def criar_tarefa(lawsuit_id, destinatario, tipo, texto=TEXTO_TAREFA):
    from advbox_integration import _request
    payload = {
        'lawsuits_id': str(lawsuit_id),
        'start_date': date.today().isoformat(),
        'from': str(CARGOS['TITULAR']['advbox_id']),
        'guests': [str(destinatario)],
        'tasks_id': str(tipo),
        'comments': texto,
        'important': True,          # importante, nao urgente (pedido do Dr. Alvaro)
    }
    r = _request('POST', '/posts', json_data=payload)
    return bool(r and r.get('success')), (r or {}).get('posts_id')


# ------------------------------------------------------------------ rotina

def executar(criar=False, dias=3):
    print(f'=== DEPOSITOS JUDICIAIS (e-mail -> ADVBOX) {datetime.now():%d/%m/%Y %H:%M} ===')
    print('Modo: CRIA TAREFAS' if criar else 'Modo: so mostra (sem --criar-tarefas nada e criado)')
    if not ambiente.tem_credencial('ADVBOX_API_TOKEN'):
        print('Sem ADVBOX_API_TOKEN no config/.env. Nada feito.')
        return 1
    try:
        achados = emails_de_deposito(dias)
    except Exception as e:
        print(f'ERRO ao ler o Gmail: {e}')
        return 1
    print(f'{len(achados)} e-mail(s) de deposito nos ultimos {dias} dia(s).')

    from advbox_integration import buscar_tipo_tarefa
    from config import equipe
    tipo = buscar_tipo_tarefa(TIPO_TAREFA)
    if not tipo:
        print(f'PARADO: tipo de tarefa "{TIPO_TAREFA}" nao encontrado no ADVBOX.')
        return 1
    alvaro = CARGOS['TITULAR']['advbox_id']
    interno = getattr(equipe, 'PROCESSO_INTERNO_DEPOSITOS', '')
    ctrl = _ler_controle()
    erros = 0

    for m in sorted(achados, key=lambda x: x['data']):
        if m['id'] in ctrl:
            continue
        desde = m['data'].date().isoformat()
        print(f"\n- {m['data']:%d/%m %H:%M} | {m['assunto']} | processo(s): {', '.join(m['processos']) or 'NAO ACHADO'}")
        feito = True
        alvos = []   # (lawsuit_id, destinatario, texto, rotulo)
        # Alvara transferido para a conta da KF: recibo pronto + tarefa "RECIBO PRONTO, CONFERIR e chamar
        # o cliente" (FINANCEIRO/recibo.py) no lugar da tarefa generica. Pedido do Dr. Alvaro, 16/12/2026.
        sid = recibo.ler_sidejud(m.get('corpo', ''))
        if sid.get('para_kf'):
            if not criar:
                print(f"   geraria o RECIBO de {sid['processo']} (R$ {sid['valor']} na conta da KF)")
                continue
            try:
                ok = recibo.gerar_do_alvara(sid, criar=True)
            except Exception as e:   # noqa: BLE001 - recibo falhou: cai na tarefa generica abaixo
                print(f'   RECIBO FALHOU: {e}')
                ok = None
            if ok:
                ctrl[m['id']] = {'data': m['data'].isoformat(), 'processos': m['processos'], 'recibo': ok['docx']}
                continue
            print('   recibo nao gerado: segue a tarefa generica de deposito')
        if not m['processos']:
            texto = f"{TEXTO_TAREFA}. E-mail de deposito judicial sem numero de processo ({m['data']:%d/%m/%Y})."
            alvos.append((interno, alvaro, texto, 'sem numero de processo'))
        for numero in m['processos']:
            cards = cards_do_processo(numero)
            if not cards:
                texto = f"{TEXTO_TAREFA}. Processo {numero} nao encontrado no ADVBOX."
                alvos.append((interno, alvaro, texto, f'{numero} fora do ADVBOX'))
            for p in cards:
                resp = p.get('responsible_id') or alvaro
                alvos.append((p['id'], resp, TEXTO_TAREFA, f"{numero} card {p['id']} -> {p.get('responsible') or 'Dr. Alvaro'}"))

        for lawsuit_id, destinatario, texto, rotulo in alvos:
            if not lawsuit_id:
                print(f'   AVISO: {rotulo}; falta PROCESSO_INTERNO_DEPOSITOS em config/equipe.py. Conferir a mao.')
                feito = False   # volta a avisar nas proximas rodadas (janela de --dias)
                continue
            if texto == TEXTO_TAREFA and ja_tem_tarefa(lawsuit_id, desde):
                print(f'   ja tem tarefa: {rotulo}')
                continue
            if not criar:
                print(f'   criaria: {rotulo}')
                feito = False
                continue
            ok, pid = criar_tarefa(lawsuit_id, destinatario, tipo, texto)
            print(f"   {'CRIADA' if ok else 'FALHOU'}: {rotulo}" + (f' (tarefa {pid})' if pid else ''))
            if not ok:
                feito, erros = False, erros + 1
        if feito:
            ctrl[m['id']] = {'data': m['data'].isoformat(), 'processos': m['processos']}
    if criar:
        _gravar_controle(ctrl)
    return 1 if erros else 0


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--criar-tarefas', action='store_true')
    ap.add_argument('--dias', type=int, default=3)
    a = ap.parse_args()
    sys.exit(executar(criar=a.criar_tarefas, dias=a.dias))
