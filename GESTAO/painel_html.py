"""
Monta o HTML do painel de gestao a partir do dicionario de coleta.py.
Um arquivo so, sem internet: graficos em SVG feitos aqui, tooltip e busca em JS puro.
"""
import html
from datetime import date

DIAS_SEMANA = ('seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom')


def e(t):
    return html.escape(str(t if t is not None else ''))


def brl(v, casas=2):
    if v is None:
        return '—'
    return 'R$ ' + f'{v:,.{casas}f}'.replace(',', 'X').replace('.', ',').replace('X', '.')


def num(v):
    return f'{int(v):,}'.replace(',', '.') if v is not None else '—'


def pct(v, casas=0):
    return '—' if v is None else f'{v * 100:.{casas}f}%'.replace('.', ',')


def dbr(iso, ano=False):
    try:
        d = date.fromisoformat(iso[:10])
    except (TypeError, ValueError):
        return iso or '—'
    return d.strftime('%d/%m/%Y' if ano else '%d/%m')


def soma(serie, desde=None):
    return sum(v for k, v in serie.items() if desde is None or k >= desde)


# ------------------------------------------------------------------ graficos

def grafico_barras(series, altura=170, formato=num, rotulo_y=''):
    """
    series: [(nome, {dia_iso: valor}, var_css)] - 1 ou 2 series, mesmos dias.
    Barras agrupadas por dia, um eixo so. Tooltip em data-tip.
    """
    dias = list(series[0][1].keys())
    n, ns = len(dias), len(series)
    maximo = max([max(s[1].values() or [0]) for s in series] + [0]) or 1
    passo = _passo_eixo(maximo)
    topo = passo * (int(maximo / passo) + (0 if maximo % passo == 0 else 1)) or 1
    esq, dir_, cima, baixo = 40, 8, 10, 26
    largura = 760
    w_area = largura - esq - dir_
    h_area = altura - cima - baixo
    slot = w_area / n
    gap = 2
    bw = max(2.0, (slot - 4 - gap * (ns - 1)) / ns)
    p = [f'<svg class="chart" viewBox="0 0 {largura} {altura}" role="img" aria-label="{e(rotulo_y)}">']
    v = 0
    while v <= topo + 1e-9:
        y = cima + h_area - (v / topo) * h_area
        p.append(f'<line x1="{esq}" x2="{largura - dir_}" y1="{y:.1f}" y2="{y:.1f}" class="grid"/>')
        p.append(f'<text x="{esq - 6}" y="{y + 4:.1f}" class="eixo" text-anchor="end">{e(_curto(v, formato))}</text>')
        v += passo
    hoje_iso = date.today().isoformat()
    for i, d in enumerate(dias):
        x0 = esq + i * slot + 2
        dt = date.fromisoformat(d)
        partes = [f'{DIAS_SEMANA[dt.weekday()]} {dbr(d)}']
        for j, (nome, s, cor) in enumerate(series):
            val = s.get(d, 0) or 0
            h = (val / topo) * h_area
            x = x0 + j * (bw + gap)
            y = cima + h_area - h
            partes.append(f'{nome}: {formato(val)}')
            if h > 0:
                r = min(4, bw / 2, h)
                p.append(f'<path d="{_barra(x, y, bw, h, r)}" fill="var({cor})"/>')
        # alvo de hover maior que a barra
        p.append(f'<rect x="{esq + i * slot:.1f}" y="{cima}" width="{slot:.1f}" height="{h_area}" '
                 f'class="alvo" data-tip="{e(" | ".join(partes))}"/>')
        if i % max(1, n // 10) == 0 or d == hoje_iso:
            p.append(f'<text x="{x0 + (slot - 4) / 2:.1f}" y="{altura - 8}" class="eixo" text-anchor="middle">'
                     f'{dbr(d)}</text>')
    p.append(f'<line x1="{esq}" x2="{largura - dir_}" y1="{cima + h_area}" y2="{cima + h_area}" class="base"/>')
    p.append('</svg>')
    legenda = ''
    if ns > 1:
        legenda = '<div class="legenda">' + ''.join(
            f'<span><i style="background:var({c})"></i>{e(nm)}</span>' for nm, _, c in series) + '</div>'
    return legenda + ''.join(p)


def _barra(x, y, w, h, r):
    """Barra com cantos arredondados so no topo, ancorada na base."""
    return (f'M{x:.1f},{y + h:.1f} L{x:.1f},{y + r:.1f} Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f} '
            f'L{x + w - r:.1f},{y:.1f} Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f} L{x + w:.1f},{y + h:.1f} Z')


def _passo_eixo(maximo):
    import math
    bruto = maximo / 3
    mag = 10 ** math.floor(math.log10(bruto)) if bruto > 0 else 1
    for m in (1, 2, 2.5, 5, 10):
        if bruto <= m * mag:
            return m * mag
    return 10 * mag


def _curto(v, formato):
    if formato is num:
        return num(v)
    return brl(v, 0)


def barras_horizontais(itens, formato=num, cor='--s1'):
    """itens: [(rotulo, valor, detalhe)] -> lista com barra proporcional (HTML)."""
    if not itens:
        return '<p class="vazio">Nada no período.</p>'
    maximo = max(v for _, v, _ in itens) or 1
    linhas = []
    for rot, v, det in itens:
        w = max(0.5, v / maximo * 100)
        linhas.append(f'<div class="hb" data-tip="{e(rot)}: {e(formato(v))}{(" | " + e(det)) if det else ""}">'
                      f'<span class="hb-rot">{e(rot)}</span>'
                      f'<span class="hb-trilho"><span class="hb-barra" style="width:{w:.1f}%;background:var({cor})">'
                      f'</span></span><span class="hb-val">{e(formato(v))}</span></div>')
    return '<div class="hbs">' + ''.join(linhas) + '</div>'


# ------------------------------------------------------------------ pecas

def tile(rotulo, valor, sub='', status=''):
    icone = {'ruim': '▲ ', 'bom': '✓ ', 'alerta': '! '}.get(status, '')
    sub_html = f'<div class="tile-sub {status}">{icone}{sub}</div>' if sub else ''
    return f'<div class="tile"><div class="tile-rot">{rotulo}</div><div class="tile-val">{valor}</div>{sub_html}</div>'


def erro_fonte(nome, d):
    return f'<div class="aviso ruim">▲ {e(nome)} indisponível: {e(d.get("erro"))}</div>'


def tabela(cabecalho, linhas, classe='', alinhar_dir=()):
    th = ''.join(f'<th class="{"dir" if i in alinhar_dir else ""}">{e(c)}</th>' for i, c in enumerate(cabecalho))
    trs = []
    for ln in linhas:
        trs.append('<tr>' + ''.join(f'<td class="{"dir" if i in alinhar_dir else ""}">{c}</td>'
                                    for i, c in enumerate(ln)) + '</tr>')
    if not trs:
        trs.append(f'<tr><td colspan="{len(cabecalho)}" class="vazio">Nada no período.</td></tr>')
    return f'<div class="tabela-wrap"><table class="{classe}"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'


# ------------------------------------------------------------------ painel

def montar(d):
    hoje = d['hoje']
    from datetime import timedelta
    h = date.fromisoformat(hoje)
    sete = (h - timedelta(days=6)).isoformat()
    meta, grape, adv, djen = d.get('meta', {}), d.get('grape', {}), d.get('advbox', {}), d.get('djen', {})
    corpo = []

    # ===== KPIs
    tiles = []
    if 'erro' not in grape:
        s = grape['leads_dia']
        tiles.append(tile('Contatos novos no WhatsApp', num(s.get(hoje, 0)),
                          f'7 dias: {num(soma(s, sete))} · {d["dias"]} dias: {num(soma(s))}'))
    if 'erro' not in meta:
        s = {k: v['leads'] for k, v in meta['diario'].items()}
        tiles.append(tile('Leads Meta Ads (hoje)', num(s.get(hoje, 0)),
                          f'7 dias: {num(soma(s, sete))} · {d["dias"]} dias: {num(soma(s))}'))
        sem, ant = meta['semana'], meta['semana_anterior']
        st, sub = '', f'semana anterior: {brl(ant["cpl"])}'
        if sem['cpl'] and ant['cpl']:
            var = sem['cpl'] / ant['cpl'] - 1
            st = 'bom' if var <= -0.1 else ('ruim' if var >= 0.15 else '')
            sub = f'{var * 100:+.0f}% vs semana anterior ({brl(ant["cpl"])})'.replace('.', ',')
        tiles.append(tile('Custo por lead · 7 dias', brl(sem['cpl']), sub, st))
        tiles.append(tile('Investimento Meta · 7 dias', brl(sem['gasto']),
                          f'{d["dias"]} dias: {brl(meta["periodo"]["gasto"])}'))
    if 'erro' not in adv:
        c = adv['contratos_dia']
        tiles.append(tile('Contratos fechados (hoje)', num(c.get(hoje, 0)),
                          f'7 dias: {num(soma(c, sete))} · {d["dias"]} dias: {num(soma(c))}'))
        s = adv['despachadas_dia']
        tiles.append(tile('Tarefas despachadas (hoje)', num(s.get(hoje, 0)),
                          f'7 dias: {num(soma(s, sete))} · {d["dias"]} dias: {num(soma(s))}'))
        n_atr = len(adv['atrasadas'])
        velhas = adv['faixas']['31-90 dias'] + adv['faixas']['mais de 90 dias']
        tiles.append(tile('Tarefas atrasadas', num(n_atr), f'{num(velhas)} com mais de 30 dias',
                          'ruim' if n_atr else 'bom'))
    if 'erro' not in djen:
        ds = djen['dias_sem_varredura']
        venc = djen.get('internos_vencidos', 0)
        tiles.append(tile('Prazos DJEN em aberto', num(len(djen['prazos'])),
                          (f'{num(venc)} com prazo interno vencido · ' if venc else '')
                          + f'última varredura {dbr(djen["ultima"])}' + (f' (há {ds} dias)' if ds else ''),
                          'ruim' if venc or (ds and ds > 1) else ''))
        if 'revisao_manual' in djen:
            tiles.append(tile('Publicações DJEN (última varredura)', num(djen['publicacoes']),
                              f'{num(djen["revisao_manual"])} para revisão manual',
                              'ruim' if djen['revisao_manual'] else ''))
    corpo.append(f'<section class="tiles" id="resumo">{"".join(tiles)}</section>')

    avisos = [erro_fonte(n, x) for n, x in (('Meta Ads', meta), ('GrapeCRM', grape), ('ADVBOX', adv), ('DJEN', djen))
              if 'erro' in x]
    if 'erro' not in djen and (djen['dias_sem_varredura'] or 0) > 1:
        avisos.append(f'<div class="aviso ruim">▲ A varredura do DJEN não roda desde {dbr(djen["ultima"], True)}: '
                      'conferir na VPS a rotina "kuster-controladoria-varredura" (07:30) e o log '
                      'logs/controladoria_varredura.log.</div>')
    if 'erro' not in djen and djen.get('origem', 'VPS') != 'VPS':
        avisos.append(f'<div class="aviso">• Controladoria lida de: {e(djen["origem"])} (a VPS não respondeu '
                      'agora; conferir VPS_SSH no config/.env).</div>')
    if avisos:
        corpo.insert(0, '<section>' + ''.join(avisos) + '</section>')

    # ===== COMERCIAL
    sec = ['<section class="card" id="comercial"><h2>Comercial · leads por dia</h2>']
    series = []
    if 'erro' not in grape:
        series.append(('Contatos novos no WhatsApp (Grape)', grape['leads_dia'], '--s1'))
    if 'erro' not in meta:
        series.append(('Leads Meta Ads', {k: v['leads'] for k, v in meta['diario'].items()}, '--s2'))
    if series:
        sec.append(grafico_barras(series, rotulo_y='Leads por dia'))
    if 'erro' not in grape:
        conv = grape['conversao_coorte']
        sec.append('<div class="duas">')
        funil = [(f['coluna'], f['cards'], f['quadro']) for f in grape['funil']]
        sec.append('<div><h3>Funil no Grape agora (cards por coluna)</h3>' + barras_horizontais(funil) + '</div>')
        coorte = [(k, v, '') for k, v in grape['coorte'].items()]
        sec.append(f'<div><h3>Onde estão os {num(soma(grape["leads_dia"]))} contatos dos últimos {d["dias"]} dias</h3>'
                   + barras_horizontais(coorte, cor='--s3')
                   + f'<p class="nota">Já em coluna de contrato fechado/operacional: <b>{num(grape["coorte_fechados"])}</b> '
                     f'({pct(conv, 1)} de conversão).</p></div>')
        sec.append('</div>')
    sec.append('</section>')
    corpo.append(''.join(sec))

    # ===== CAMPANHAS
    if 'erro' not in meta:
        sec = ['<section class="card" id="campanhas"><h2>Campanhas Meta Ads · últimos ' + str(d['dias']) + ' dias</h2>']
        if meta['ativas']:
            sec.append('<p class="nota">Ativas agora: ' + ' · '.join(
                e(a['nome']) + (f' ({brl(a["orcamento_dia"], 0)}/dia)' if a['orcamento_dia'] else '')
                for a in meta['ativas']) + '</p>')
        sec.append('<h3>Leitura automática</h3><ul class="analise">' + ''.join(
            f'<li class="{n}"><span>{ {"bom": "✓", "ruim": "▲"}.get(n, "•") }</span>{e(t)}</li>'
            for n, t in meta['analise']) + '</ul>')
        sec.append('<h3>Investimento por dia</h3>')
        sec.append(grafico_barras([('Investimento', {k: v['gasto'] for k, v in meta['diario'].items()}, '--s1')],
                                  altura=150, formato=brl, rotulo_y='Investimento por dia'))
        linhas = []
        for c in meta['campanhas']:
            u7 = c.get('ult7') or {}
            ativo = '<span class="pill bom">ativa</span>' if c['status'] == 'ACTIVE' else '<span class="pill">pausada</span>'
            linhas.append([f'{e(c["campanha"])} {ativo}', brl(c['gasto']), num(c['impressoes']),
                           f'{c["ctr"]:.2f}%'.replace('.', ','), brl(c['cpc']), f'{c["frequencia"]:.2f}'.replace('.', ','),
                           num(c['leads']), brl(c['cpl']), brl(u7.get('cpl')) if u7 else '—'])
        sec.append('<h3>Por campanha</h3>' + tabela(
            ['Campanha', 'Investido', 'Impressões', 'CTR link', 'CPC', 'Freq.', 'Leads', 'CPL', 'CPL 7d'],
            linhas, alinhar_dir=range(1, 9)))
        linhas = [[e(a['anuncio']), e(a['campanha']), brl(a['gasto']), f'{a["ctr"]:.2f}%'.replace('.', ','),
                   num(a['leads']), brl(a['cpl'])] for a in meta['anuncios'][:20]]
        sec.append('<h3>Por anúncio (os 20 que mais gastaram)</h3>' + tabela(
            ['Anúncio', 'Campanha', 'Investido', 'CTR link', 'Leads', 'CPL'], linhas, alinhar_dir=(2, 3, 4, 5)))
        sec.append('</section>')
        corpo.append(''.join(sec))

    # ===== CONTRATOS
    if 'erro' not in adv:
        sec = ['<section class="card" id="contratos"><h2>Contratos fechados</h2>',
               '<p class="nota">Tarefa "CONTRATO DE HONORÁRIOS" concluída no ADVBOX.'
               + (f' No Grape, {num(grape["fechado_aguardando"])} card(s) em "Fechado - aguardando iniciar ação".'
                  if 'erro' not in grape else '') + '</p>']
        sec.append(grafico_barras([('Contratos', adv['contratos_dia'], '--s3')], altura=140, rotulo_y='Contratos por dia'))
        sec.append(tabela(['Data', 'Cliente', 'Baixa por'],
                          [[dbr(c['data']), e(c['cliente']), e(c['quem'])] for c in adv['contratos']]))
        sec.append('</section>')
        corpo.append(''.join(sec))

        # ===== CONTROLADORIA
        sec = ['<section class="card" id="controladoria"><h2>Controladoria despachada</h2>',
               '<p class="nota">Baixas de tarefa no ADVBOX por dia (sem "COMENTÁRIO", alertas e contratos).</p>']
        sec.append(grafico_barras([('Tarefas despachadas', adv['despachadas_dia'], '--s1')], altura=150,
                                  rotulo_y='Tarefas despachadas por dia'))
        sec.append('<div class="duas"><div><h3>Por pessoa</h3>' + tabela(
            ['Pessoa', 'Hoje', '7 dias', f'{d["dias"]} dias', 'Atrasadas'],
            [[e(n), num(v['hoje']), num(v['semana']), num(v['periodo']),
              num(adv['atraso_pessoa'].get(n, {}).get('atrasadas', 0))]
             for n, v in adv['por_pessoa'].items()], alinhar_dir=(1, 2, 3, 4)) + '</div>')
        sec.append('<div><h3>O que mais foi despachado</h3>' + barras_horizontais(
            [(k, v, '') for k, v in adv['por_tipo'].items()], cor='--s7') + '</div></div>')
        if 'erro' not in djen and djen['prazos']:
            def _situacao(p):
                interno = p.get('interno') or ''
                if interno and interno < hoje:
                    return '<span class="pill ruim">interno vencido</span>'
                if interno and interno <= (h + timedelta(days=2)).isoformat():
                    return '<span class="pill">urgente</span>'
                return ''

            def _link(p):
                url = str(p.get('link') or '')
                return f'<a href="{e(url)}" target="_blank" rel="noopener">abrir</a>' if url.startswith('https://') else '—'

            sec.append(f'<h3>Prazos do DJEN em aberto ({num(len(djen["prazos"]))})</h3>' + tabela(
                ['', 'Interno', 'Fatal', 'Processo', 'Cliente', 'O quê', 'Responsável', 'Publicação'],
                [[_situacao(p), dbr(p.get('interno')) if p.get('interno') else '—', dbr(p['fatal']),
                  e(p['processo']), e(p['cliente']), e(p['rotulo']), e(p['responsavel']), _link(p)]
                 for p in djen['prazos']]))
        if 'erro' not in djen and djen.get('por_tipo'):
            hora = f' às {djen["ultima_hora"]}' if djen.get('ultima_hora') else ''
            sec.append(f'<h3>Última varredura do DJEN ({dbr(djen["ultima"])}{hora}): '
                       f'{num(djen["publicacoes"])} publicação(ões)</h3>'
                       + barras_horizontais([(k, v, '') for k, v in djen['por_tipo'].items()], cor='--s7'))
        sec.append('</section>')
        corpo.append(''.join(sec))

        # ===== ATRASADAS
        f = adv['faixas']
        sec = ['<section class="card" id="atrasadas"><h2>Tarefas atrasadas</h2><div class="tiles mini">',
               tile('Vencem hoje', num(adv['vence_hoje'])), tile('Próximos 7 dias', num(adv['proximos_7']))]
        for k, v in f.items():
            sec.append(tile(f'Atraso {k}', num(v), status='ruim' if v and k != '1-7 dias' else ''))
        sec.append('</div><div class="duas"><div><h3>Atrasadas por pessoa</h3>')
        sec.append(barras_horizontais([(n, v['atrasadas'], f'{v["mais_de_30"]} com mais de 30 dias')
                                       for n, v in adv['atraso_pessoa'].items()], cor='--s8'))
        sec.append('</div><div><h3>Atrasadas por tipo</h3>')
        from collections import Counter
        tipos = Counter(a['tipo'] for a in adv['atrasadas']).most_common(10)
        sec.append(barras_horizontais([(k, v, '') for k, v in tipos], cor='--s8') + '</div></div>')
        sec.append('<h3>Lista (urgentes primeiro, depois as mais antigas)</h3>'
                   '<input id="busca" type="search" placeholder="Filtrar por pessoa, cliente, tipo, processo..." '
                   'aria-label="Filtrar tarefas atrasadas">')
        sec.append(tabela(['Atraso', 'Data', 'Tipo', 'Cliente', 'Processo', 'Responsável'],
                          [[f'<b>{a["dias"]} d</b>' + (' <span class="pill ruim">urgente</span>' if a['urgente'] else ''),
                            dbr(a['data'], True) + (' <span class="pill">prazo</span>' if a['fatal'] else ''),
                            e(a['tipo']), e(a['cliente']), e(a['processo']), e(', '.join(a['responsaveis']))]
                           for a in adv['atrasadas']], classe='filtravel'))
        if adv['comentarios_abertos']:
            sec.append(f'<p class="nota">Fora da conta: {num(adv["comentarios_abertos"])} "COMENTÁRIO(s)" em aberto '
                       '(anotação, não tarefa).</p>')
        sec.append('</section>')
        corpo.append(''.join(sec))

    gerado = d['gerado_em'].replace('T', ' ')[:16]
    html_corpo = '\n'.join(corpo)
    menu = ''.join(f'<a href="#{i}" data-sec="{i}">{rot}</a>' for i, rot in MENU if f'id="{i}"' in html_corpo)
    return PAGINA.replace('{{TITULO}}', f'Painel de Gestão · {dbr(hoje, True)}') \
                 .replace('{{GERADO}}', f'{dbr(gerado[:10], True)} às {gerado[11:]}') \
                 .replace('{{LOGO}}', _logo()) \
                 .replace('{{MENU}}', menu) \
                 .replace('{{EXEMPLO}}', '<div class="aviso">Dados FICTÍCIOS (--exemplo)</div>' if d.get('exemplo') else '') \
                 .replace('{{CORPO}}', html_corpo)


MENU = (('resumo', 'Resumo do dia'), ('comercial', 'Comercial'), ('campanhas', 'Campanhas Meta'),
        ('contratos', 'Contratos'), ('controladoria', 'Controladoria'), ('atrasadas', 'Tarefas atrasadas'))


def _logo():
    """Brasao K&F (recortado do timbrado oficial) embutido: o HTML continua sendo um arquivo so."""
    import base64
    import os
    caminho = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'brasao_kf.png')
    try:
        with open(caminho, 'rb') as fh:
            b64 = base64.b64encode(fh.read()).decode('ascii')
    except OSError:
        return '<span class="brasao-txt">K&amp;F</span>'
    return f'<img class="brasao" src="data:image/png;base64,{b64}" alt="Brasão Küster &amp; Francisco">'


PAGINA = """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Painel de Gestão K&amp;F</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@500;600&family=Montserrat:wght@500;600&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<style>
/* Cores do timbrado K&F: dourado do brasao (#C2A86B) e grafite das faixas (#45494A) */
:root{color-scheme:light;--ouro:#C2A86B;--ouro-txt:#8C7240;--grafite:#45494A;
--bg:#F5F3EE;--surface:#FFFFFF;--line:#E3DED2;--grid:#EEEBE4;--t1:#1F2223;--t2:#4F5354;--t3:#7D8081;
--s1:#C2A86B;--s2:#45494A;--s3:#6F8A6A;--s7:#8C7240;--s8:#B5523B;--good:#3E8E41;--bad:#C0392B;
--side-bg:#45494A;--side-t:#EEEAE0;--side-mut:#B4B1A9;--side-hover:rgba(255,255,255,.07);
--f-tit:"Playfair Display",Georgia,"Times New Roman",serif;--f-rot:Montserrat,"Segoe UI",system-ui,sans-serif;
--f-txt:Inter,"Segoe UI",system-ui,-apple-system,sans-serif}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){color-scheme:dark;--ouro-txt:#D7BD84;
--bg:#151617;--surface:#1E2021;--line:#34383A;--grid:#2A2D2E;--t1:#F0EDE6;--t2:#C9C5BB;--t3:#94918A;
--s1:#C9AE72;--s2:#A9ADAE;--s3:#86A381;--s7:#D7BD84;--s8:#D9705A;--good:#5DB760;--bad:#E06A5A;--side-bg:#2B2E2F}}
:root[data-theme="dark"]{color-scheme:dark;--ouro-txt:#D7BD84;
--bg:#151617;--surface:#1E2021;--line:#34383A;--grid:#2A2D2E;--t1:#F0EDE6;--t2:#C9C5BB;--t3:#94918A;
--s1:#C9AE72;--s2:#A9ADAE;--s3:#86A381;--s7:#D7BD84;--s8:#D9705A;--good:#5DB760;--bad:#E06A5A;--side-bg:#2B2E2F}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:16px}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;background:var(--bg);color:var(--t1);font:14px/1.45 var(--f-txt);overflow-x:hidden}
/* ---- barra lateral */
.lateral{position:fixed;inset:0 auto 0 0;width:252px;background:var(--side-bg);color:var(--side-t);
display:flex;flex-direction:column;gap:22px;padding:26px 18px 18px;border-right:3px solid var(--ouro);overflow-y:auto;z-index:5}
.marca{display:flex;flex-direction:column;align-items:center;text-align:center;gap:10px;padding-bottom:20px;
border-bottom:1px solid rgba(194,168,107,.35)}
.brasao{width:92px;height:auto;display:block}
.brasao-txt{font:600 28px var(--f-tit);color:var(--ouro)}
.marca-nome{font:500 17px/1.2 var(--f-tit);letter-spacing:.06em;color:var(--side-t)}
.marca-sub{font:600 9.5px/1.4 var(--f-rot);letter-spacing:.14em;text-transform:uppercase;color:var(--ouro)}
.menu{display:flex;flex-direction:column;gap:2px}
.menu-rot{font:600 10px var(--f-rot);letter-spacing:.14em;text-transform:uppercase;color:var(--side-mut);margin:0 12px 6px}
.menu a{display:block;padding:9px 12px;border-radius:8px;border-left:3px solid transparent;color:var(--side-t);
text-decoration:none;font:500 13px var(--f-rot)}
.menu a:hover{background:var(--side-hover)}
.menu a:focus-visible{outline:2px solid var(--ouro);outline-offset:1px}
.menu a.ativo{background:rgba(194,168,107,.16);border-left-color:var(--ouro);color:var(--ouro)}
.lateral-pe{margin-top:auto;font-size:11.5px;color:var(--side-mut);display:flex;flex-direction:column;gap:8px;line-height:1.4}
.lateral-pe b{color:var(--side-t);font-weight:500}
button.tema{background:none;border:1px solid rgba(194,168,107,.55);color:var(--side-t);border-radius:8px;padding:6px 10px;
cursor:pointer;font:500 12px var(--f-rot);align-self:flex-start}
button.tema:hover{background:var(--side-hover)}button.tema:focus-visible{outline:2px solid var(--ouro);outline-offset:2px}
/* ---- conteudo */
main{margin-left:252px;padding:28px max(16px,2.4vw) 60px;max-width:1492px}
.topo{margin-bottom:20px;padding-bottom:14px;border-bottom:3px solid var(--grafite);box-shadow:0 3px 0 var(--ouro)}
.topo-eyebrow{font:600 10.5px var(--f-rot);letter-spacing:.14em;text-transform:uppercase;color:var(--ouro-txt);margin:0 0 4px}
h1{font:600 28px/1.15 var(--f-tit);margin:0;text-wrap:balance;font-variant-numeric:lining-nums}
.sub{color:var(--t3);font-size:12.5px;margin-top:4px}
h2{font:600 19px/1.25 var(--f-tit);margin:0 0 14px;color:var(--t1)}
h2::after{content:"";display:block;width:36px;height:2px;background:var(--ouro);margin-top:6px}
h3{font:600 11px var(--f-rot);margin:20px 0 8px;color:var(--t2);text-transform:uppercase;letter-spacing:.1em}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(185px,1fr));gap:12px;margin-bottom:18px}
.tiles.mini{grid-template-columns:repeat(auto-fill,minmax(140px,1fr))}
.tile{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:13px 15px;min-width:0}
.tile-rot{font:600 10.5px/1.35 var(--f-rot);color:var(--t2);text-transform:uppercase;letter-spacing:.06em}
.tile-val{font:600 28px/1.15 var(--f-tit);margin:6px 0 2px;font-variant-numeric:lining-nums tabular-nums;color:var(--t1)}
.tile-sub{font-size:12px;color:var(--t3)}.tile-sub.ruim{color:var(--bad)}.tile-sub.bom{color:var(--good)}
.card{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:20px 22px;margin-bottom:18px;min-width:0}
.chart{width:100%;height:auto;display:block}.grid{stroke:var(--grid);stroke-width:1}.base{stroke:var(--t3);stroke-width:1}
.eixo{fill:var(--t3);font-size:11px;font-family:var(--f-txt)}.alvo{fill:transparent;cursor:crosshair}.alvo:hover{fill:var(--t1);fill-opacity:.05}
.legenda{display:flex;gap:16px;flex-wrap:wrap;font-size:12px;color:var(--t2);margin-bottom:4px}
.legenda i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.duas{display:grid;grid-template-columns:1fr 1fr;gap:28px}.duas>div{min-width:0}@media (max-width:1100px){.duas{grid-template-columns:1fr}}
.hbs{display:flex;flex-direction:column;gap:5px}
.hb{display:grid;grid-template-columns:minmax(110px,40%) 1fr 48px;gap:8px;align-items:center;font-size:12.5px}
.hb-rot{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--t2)}
.hb-trilho{background:var(--grid);border-radius:4px;height:10px;overflow:hidden}
.hb-barra{display:block;height:100%;border-radius:0 4px 4px 0}
.hb-val{text-align:right;font-variant-numeric:tabular-nums}
.tabela-wrap{overflow-x:auto;max-height:520px;overflow-y:auto;border:1px solid var(--line);border-radius:8px}
table{border-collapse:collapse;width:100%;font-size:12.5px}
th{position:sticky;top:0;background:var(--surface);text-align:left;color:var(--t2);font:600 10.5px var(--f-rot);
text-transform:uppercase;letter-spacing:.06em;border-bottom:2px solid var(--ouro);padding:8px 10px;white-space:nowrap}
td{padding:6px 10px;border-bottom:1px solid var(--grid);vertical-align:top}.dir{text-align:right;font-variant-numeric:tabular-nums}
td a{color:var(--ouro-txt);font-weight:500}
tbody tr:hover{background:var(--grid)}
.pill{display:inline-block;font-size:10.5px;padding:0 6px;border-radius:9px;border:1px solid var(--line);color:var(--t2);
margin-left:4px}.pill.bom{color:var(--good);border-color:var(--good)}.pill.ruim{color:var(--bad);border-color:var(--bad)}
.analise{list-style:none;padding:0;margin:0;display:flex;flex-direction:column;gap:6px}
.analise li{display:flex;gap:8px;font-size:13px}.analise li span{width:14px;flex:none;font-weight:700}
.analise li.bom span{color:var(--good)}.analise li.ruim span{color:var(--bad)}.analise li.neutro{color:var(--t3)}
.nota{font-size:12.5px;color:var(--t2);margin:6px 0}.vazio{color:var(--t3);font-size:12.5px}
.aviso{background:var(--surface);border:1px solid var(--line);border-left:4px solid var(--ouro);border-radius:8px;
padding:8px 12px;margin-bottom:8px;font-size:13px}.aviso.ruim{border-left-color:var(--bad)}
#busca{width:100%;max-width:420px;padding:7px 10px;border:1px solid var(--line);border-radius:8px;background:var(--bg);
color:var(--t1);margin-bottom:8px;font:inherit}#busca:focus-visible{outline:2px solid var(--ouro);outline-offset:1px}
#tip{position:fixed;pointer-events:none;background:var(--grafite);color:#F5F3EE;font-size:12px;padding:6px 9px;
border-radius:6px;max-width:320px;display:none;z-index:9;white-space:pre-line;border-left:3px solid var(--ouro)}
section[id]{scroll-margin-top:16px}
/* ---- celular e janela estreita: a lateral vira barra no topo */
@media (max-width:900px){
.lateral{position:sticky;top:0;inset:auto;width:auto;flex-direction:row;align-items:center;gap:12px;padding:10px 16px;
border-right:0;border-bottom:3px solid var(--ouro);overflow:visible}
.marca{flex-direction:row;padding:0;border:0;gap:8px;text-align:left}.brasao{width:40px}
.marca-sub,.menu-rot,.lateral-pe span{display:none}
.marca-nome{font-size:13px}
.menu{flex-direction:row;overflow-x:auto;flex:1;min-width:0;gap:4px;scrollbar-width:none}
.marca{flex:none}.lateral-pe{flex:none}button.tema{padding:5px 8px;font-size:11px}
.menu a{white-space:nowrap;border-left:0;border-bottom:2px solid transparent;border-radius:6px;padding:6px 9px;font-size:12px}
.menu a.ativo{border-bottom-color:var(--ouro)}
.lateral-pe{margin:0}
main{margin-left:0;padding:20px 16px 48px}
section[id]{scroll-margin-top:72px}
}
@media (max-width:560px){.marca-nome{display:none}}
</style></head><body>
<aside class="lateral" aria-label="Navegação do painel">
<div class="marca">{{LOGO}}<div><div class="marca-nome">KÜSTER &amp; FRANCISCO</div>
<div class="marca-sub">Advocacia e Consultoria Jurídica</div></div></div>
<nav class="menu"><div class="menu-rot">Painel de gestão</div>{{MENU}}</nav>
<div class="lateral-pe"><span>Atualizado em <b>{{GERADO}}</b></span>
<span>Só leitura: nada aqui altera ADVBOX, Grape ou Meta.</span>
<button class="tema" id="tema" type="button">Tema claro/escuro</button></div>
</aside>
<main>
<header class="topo"><p class="topo-eyebrow">Küster &amp; Francisco · Ituporanga/SC</p><h1>{{TITULO}}</h1>
<div class="sub">Atualizado em {{GERADO}}</div></header>
{{EXEMPLO}}
{{CORPO}}
</main><div id="tip" role="tooltip"></div>
<script>
(function(){
var tip=document.getElementById('tip');
document.addEventListener('mousemove',function(ev){
 var t=ev.target.closest&&ev.target.closest('[data-tip]');
 if(!t){tip.style.display='none';return;}
 tip.textContent=t.getAttribute('data-tip').split(' | ').join('\\n');tip.style.display='block';
 var x=ev.clientX+14,y=ev.clientY+14;if(x+tip.offsetWidth>innerWidth-8)x=ev.clientX-tip.offsetWidth-14;
 if(y+tip.offsetHeight>innerHeight-8)y=ev.clientY-tip.offsetHeight-14;tip.style.left=x+'px';tip.style.top=y+'px';});
var b=document.getElementById('busca');
if(b)b.addEventListener('input',function(){var q=b.value.toLowerCase();
 document.querySelectorAll('table.filtravel tbody tr').forEach(function(tr){
  tr.style.display=tr.textContent.toLowerCase().indexOf(q)>=0?'':'none';});});
var r=document.documentElement;
try{var s=localStorage.getItem('tema-painel');if(s)r.setAttribute('data-theme',s);}catch(e){}
document.getElementById('tema').addEventListener('click',function(){
 var escuro=r.getAttribute('data-theme')?r.getAttribute('data-theme')==='dark':matchMedia('(prefers-color-scheme: dark)').matches;
 var n=escuro?'light':'dark';r.setAttribute('data-theme',n);try{localStorage.setItem('tema-painel',n);}catch(e){}});
/* menu lateral: marca a secao que esta na tela */
var links=[].slice.call(document.querySelectorAll('.menu a[data-sec]'));
function marcar(id){links.forEach(function(a){a.classList.toggle('ativo',a.getAttribute('data-sec')===id);});}
if(links.length){marcar(links[0].getAttribute('data-sec'));
 if('IntersectionObserver' in window){var vis={};
  var io=new IntersectionObserver(function(es){es.forEach(function(en){vis[en.target.id]=en.isIntersecting;});
   for(var i=0;i<links.length;i++){var id=links[i].getAttribute('data-sec');if(vis[id]){marcar(id);break;}}},
   {rootMargin:'-10% 0px -60% 0px'});
  links.forEach(function(a){var el=document.getElementById(a.getAttribute('data-sec'));if(el)io.observe(el);});}
 links.forEach(function(a){a.addEventListener('click',function(){marcar(a.getAttribute('data-sec'));});});}
})();
</script></body></html>
"""
