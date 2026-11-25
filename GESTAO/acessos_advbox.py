"""
Registros de acesso do ADVBOX (Gestao > Registros de acesso). So leitura.

A API do ADVBOX nao entrega o log de login; este modulo abre o ADVBOX no Chrome instalado,
com um perfil proprio (fora do repositorio), e le a tela/exporta o relatorio.

  python GESTAO/main.py acessos-login     abre a janela: a pessoa entra no ADVBOX uma vez
  python GESTAO/main.py acessos           baixa os registros (sem janela) -> SAIDA/gestao/acessos

A senha nunca e gravada: so a sessao do navegador fica no perfil local.
"""
import os
from pathlib import Path

URL_INICIO = 'https://app.advbox.com.br/'
SAIDA = Path(__file__).resolve().parent.parent / 'SAIDA'
PERFIL = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'KusterFrancisco' / 'advbox_perfil'


SESSAO = PERFIL / 'sessao.json'   # cookies da sessao (inclusive os que o Chrome apaga ao fechar)


def _abrir(p, visivel):
    import json
    PERFIL.mkdir(parents=True, exist_ok=True)
    ctx = p.chromium.launch_persistent_context(
        str(PERFIL), channel='chrome', headless=not visivel,
        accept_downloads=True, viewport={'width': 1600, 'height': 950}, locale='pt-BR')
    if SESSAO.exists():
        try:
            ctx.add_cookies(json.loads(SESSAO.read_text(encoding='utf-8')))
        except Exception:
            pass
    return ctx


def _guardar_sessao(ctx):
    import json
    cookies = [c for c in ctx.cookies() if 'advbox' in c.get('domain', '')]
    SESSAO.write_text(json.dumps(cookies), encoding='utf-8')


def _logado(page):
    u = page.url.lower()
    return 'advbox.com.br' in u and 'login' not in u and 'entrar' not in u


class SemSessao(Exception):
    """O ADVBOX pediu login de novo: rodar `python GESTAO/main.py acessos-login`."""


def _template_log(page):
    """Abre Gestao, escolhe 'Registros de acesso' e devolve (url da consulta, cabecalhos, usuarios)."""
    capt = {}

    def on_req(r):
        if 'content/management' in r.url and 'page=log' in r.url:
            capt['url'], capt['hdr'] = r.url, r.headers
    page.on('request', on_req)
    page.goto(URL_INICIO + 'management')
    page.wait_for_timeout(5000)
    if 'login' in page.url.lower():
        raise SemSessao('sessao do ADVBOX expirou')
    usuarios = page.eval_on_selector_all(
        "select[name='users_id'] option", 'els => els.filter(e => e.value).map(e => [e.value, e.text.trim()])')
    page.select_option("select[name='page']", 'log')
    for _ in range(20):
        page.wait_for_timeout(500)
        if 'url' in capt:
            break
    if 'url' not in capt:
        raise RuntimeError('a tela de Registros de acesso nao respondeu (o ADVBOX mudou?)')
    return capt['url'], capt['hdr'], usuarios


def _consultar(page, url_base, hdr, uid, d0, d1):
    from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit
    import re
    sp = urlsplit(url_base)
    q = [(k, v) for k, v in parse_qsl(sp.query, keep_blank_values=True)]
    novo = []
    for k, v in q:
        if k == 'users_id':
            v = uid
        elif k == 'date_from':
            v = 'De: ' + d0.strftime('%d/%m/%Y')
        elif k == 'date_until':
            v = 'Até: ' + d1.strftime('%d/%m/%Y')
        novo.append((k, v))
    url = urlunsplit((sp.scheme, sp.netloc, sp.path, urlencode(novo), ''))
    h = {k: v for k, v in hdr.items() if k.lower() in ('x-requested-with', 'accept', 'x-csrf-token')}
    r = page.request.get(url, headers=h)
    if r.status != 200:
        raise RuntimeError(f'ADVBOX respondeu {r.status} para os acessos')
    linhas = []
    for nome_html, data, ip, ini, fim in (r.json().get('data') or []):
        linhas.append([re.sub(r'<[^>]+>', '', str(data)).strip(), (ip or '').strip(),
                       (ini or '').strip(), (fim or '').strip()])
    return linhas


def baixar(meses=12, refazer=False, hoje=None):
    """Baixa os registros de acesso de todos os colaboradores, mes a mes, com cache dos meses fechados.
    Devolve lista [data ISO, nome, ip, primeiro login, ultimo login]."""
    import json
    from datetime import date, timedelta
    from playwright.sync_api import sync_playwright
    hoje = hoje or date.today()
    cache = Path(SAIDA) / 'gestao' / 'cache'
    cache.mkdir(parents=True, exist_ok=True)

    meses_lista = []
    a, m = hoje.year, hoje.month
    for _ in range(meses):
        meses_lista.append((a, m))
        a, m = (a, m - 1) if m > 1 else (a - 1, 12)

    saida = []
    with sync_playwright() as p:
        ctx = _abrir(p, False)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            url_base, hdr, usuarios = _template_log(page)
            usuarios = [(u, n) for u, n in usuarios if 'SUPORTE' not in n.upper()]
            for (a, m) in meses_lista:
                arq = cache / f'acessos_{a}-{m:02d}.json'
                fechado = (hoje.year, hoje.month) != (a, m) and \
                    (hoje.replace(day=1) - timedelta(days=1)).timetuple()[:2] != (a, m)
                if arq.exists() and fechado and not refazer:
                    saida += json.loads(arq.read_text(encoding='utf-8'))
                    continue
                d0 = date(a, m, 1)
                d1 = (date(a + (m == 12), m % 12 + 1, 1) - timedelta(days=1))
                mes = []
                for uid, nome in usuarios:
                    for dt, ip, ini, fim in _consultar(page, url_base, hdr, uid, d0, d1):
                        try:
                            d, mm, aa = dt.split('/')
                            iso = f'{aa}-{mm}-{d}'
                        except ValueError:
                            continue
                        mes.append([iso, nome, ip, ini, fim])
                arq.write_text(json.dumps(mes, ensure_ascii=False), encoding='utf-8')
                saida += mes
            _guardar_sessao(ctx)
        finally:
            ctx.close()
    saida.sort()
    destino = Path(SAIDA) / 'gestao' / 'acessos_advbox.json'
    destino.write_text(json.dumps({'gerado': hoje.isoformat(), 'linhas': saida}, ensure_ascii=False),
                       encoding='utf-8')
    return saida


def login(espera_min=10):
    """Abre a janela visivel e espera a pessoa entrar. Fecha sozinha quando detecta o login."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        ctx = _abrir(p, True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto(URL_INICIO)
        try:   # sem "Lembrar-me" o ADVBOX derruba a sessao quando a janela fecha
            page.get_by_label('Lembrar-me').check(timeout=5000)
        except Exception:
            pass
        print('Janela aberta: entre no ADVBOX com seu usuario e senha.')
        for _ in range(espera_min * 30):
            page.wait_for_timeout(2000)
            try:
                if _logado(page) and page.locator('text=Adicionar').count():
                    page.wait_for_timeout(3000)
                    _guardar_sessao(ctx)
                    print('Login detectado. Sessao guardada em', PERFIL)
                    ctx.close()
                    return True
            except Exception:
                pass
        ctx.close()
        print('Tempo esgotado sem login.')
        return False
