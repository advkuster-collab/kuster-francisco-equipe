"""
Relatorio da manha do pre-atendimento (Dr. Alvaro, 08/12/2026).

Quais leads a IA de pre-qualificacao e fechamento atendeu das 19h00 do dia anterior ate as 7h59 do dia do
relatorio: nome, telefone, desfecho, fase do fechamento, ficha, resumo e a conversa da janela.

SO LEITURA: le SAIDA/pre_atendimento/registro.json e as mensagens dos cards no Grape. Nao envia nada,
nao mexe em card e nao grava no registro.

    python COMERCIAL/relatorio_noturno.py                 relatorio de hoje (19h de ontem -> 7h59 de hoje)
    python COMERCIAL/relatorio_noturno.py --data 2026-12-08

Saida: SAIDA/pre_atendimento/relatorios/relatorio_ia_AAAA-MM-DD.html (tem dado de cliente: nao versionado).
Na VPS, deploy/vps_relatorio_noturno.sh roda as 8h30 e copia para o Drive (pasta RELATORIO IA PRE-ATENDIMENTO).
"""
import argparse
import html
import json
import os
import sys
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
for p in (AQUI, os.path.join(RAIZ, 'NUCLEO'), os.path.join(RAIZ, 'INTEGRACOES'), RAIZ):
    if p not in sys.path:
        sys.path.insert(0, p)

import pre_atendimento as P  # noqa: E402

TZ = ZoneInfo('America/Sao_Paulo')
INICIO_HORA, FIM_HORA = time(19, 0), time(8, 0)        # 19h00 do dia anterior ate 7h59 (fim exclusivo 8h00)
DIR_SAIDA = os.path.join(P.DIR, 'relatorios')

DESFECHO = {                                           # status do registro -> como aparece no relatorio
    P.QUALIFICANDO: 'IA ainda conversando',
    P.PASSADO: 'Qualificado - passado à vendedora',
    P.FORA: 'Fora do perfil',
    P.EQUIPE: 'Passado à equipe',
    P.HUMANO: 'Equipe assumiu a conversa',
    P.PAUSADO: 'IA pausada',
    P.PAROU: 'Parou de responder (follow-up)',
    P.SEM_WHATSAPP: 'Número sem WhatsApp',
    P.PERDIDO: 'Escritório de advocacia (Perdidos)',
    P.LIGACAO: 'Ligação combinada',
    P.ASSINOU: 'ASSINOU - AG DOCS',
    P.ASSINATURA_EQUIPE: 'Assinatura pendente - com a vendedora',
}


def janela(dia):
    ini = datetime.combine(dia - timedelta(days=1), INICIO_HORA, TZ)
    fim = datetime.combine(dia, FIM_HORA, TZ)
    return ini, fim


def _conversa(lead, grape_mod):
    """Mensagens do card, sem nota interna e sem [INFO]. Audio/imagem: usa a leitura que o pre-atendimento ja
    guardou no registro (nao transcreve de novo)."""
    enviados = {P._norm(t) for t in lead.get('textos_ia', [])}
    audios, midias = lead.get('audios') or {}, lead.get('midias') or {}
    saida = []
    for m in sorted(grape_mod.mensagens(lead['ticket_id'], limite=100), key=lambda m: m.get('created_at') or ''):
        if str(m.get('is_internal')).lower() == 'true':
            continue
        de_mim = str(m.get('is_from_me')).lower() == 'true'
        texto = (m.get('body') or '').strip()
        tipo = m.get('media_type') or ''
        if not de_mim and tipo in ('audio', 'voice', 'ptt', 'image', 'document'):
            texto = audios.get(m['id']) or midias.get(m['id']) or texto or f'[{tipo}]'
        elif not texto and tipo:
            texto = f'[{tipo}]'
        if de_mim and texto.startswith('[INFO]'):
            continue
        quem = 'lead' if not de_mim else ('ia' if P._norm(texto) in enviados else 'equipe')
        saida.append({'quem': quem, 'texto': texto, 'quando': P._dt(m.get('created_at'))})
    return saida


def coletar(dia, grape_mod=None):
    if grape_mod is None:
        import grape as grape_mod
    ini, fim = janela(dia)
    reg = P._ler()
    linhas, erros = [], []
    for lead in reg.get('leads', {}).values():
        if not lead.get('textos_ia'):
            continue
        ultima = P._dt(lead.get('ultima_ia'))
        if not ultima or ultima < ini:
            continue                                   # a IA nao falou com ele depois do inicio da janela
        try:
            msgs = _conversa(lead, grape_mod)
        except Exception as e:                         # noqa: BLE001 - um card nao derruba o relatorio
            erros.append(f"{lead.get('nome')}: {type(e).__name__}: {e}")
            continue
        na_janela = [m for m in msgs if m['quando'] and ini <= m['quando'] < fim]
        da_ia = [m for m in na_janela if m['quem'] == 'ia']
        if not da_ia:
            continue
        linhas.append({'lead': lead, 'msgs': na_janela, 'primeira': da_ia[0]['quando'], 'ultima': da_ia[-1]['quando'],
                       'n_ia': len(da_ia), 'n_lead': sum(m['quem'] == 'lead' for m in na_janela)})
    linhas.sort(key=lambda x: x['primeira'])
    return ini, fim, linhas, erros


def _e(v):
    return html.escape(str(v or ''))


def _fone(t):
    d = ''.join(c for c in str(t or '') if c.isdigit())
    if d.startswith('55') and len(d) in (12, 13):
        d = d[2:]
    if len(d) == 11:
        return f'({d[:2]}) {d[2:7]}-{d[7:]}'
    if len(d) == 10:
        return f'({d[:2]}) {d[2:6]}-{d[6:]}'
    return str(t or '-')


def _desfecho(lead):
    st = lead.get('status')
    txt = DESFECHO.get(st, st or '-')
    fim = P._dt(lead.get('finalizado_em'))
    if st == P.EQUIPE and fim and fim.astimezone(TZ).strftime('%H:%M') in ('08:00', '08:01', '08:02'):
        txt = 'IA parou às 8h (fim do horário) - com a vendedora'
    if st == P.QUALIFICANDO and lead.get('fase'):
        txt += f" (fechamento: {lead['fase']})"
    elif lead.get('fase') and st not in (P.ASSINOU,):
        txt += f" (fechamento parou na fase {lead['fase']})"
    return txt


def html_relatorio(dia, ini, fim, linhas, erros, gerado):
    cont = {}
    for x in linhas:
        k = _desfecho(x['lead']).split(' (')[0]
        if not x['n_lead']:
            k += ' (lead não respondeu)'
        cont[k] = cont.get(k, 0) + 1
    resumo = ''.join(f'<li><b>{n}</b> {_e(k)}</li>' for k, n in sorted(cont.items(), key=lambda kv: -kv[1]))
    tabela = ''.join(
        f"<tr><td>{i}</td><td><b>{_e(x['lead'].get('nome'))}</b></td><td>{_e(_fone(x['lead'].get('telefone')))}</td>"
        f"<td>{x['primeira']:%d/%m %H:%M} - {x['ultima']:%H:%M}</td><td>{x['n_ia']} / {x['n_lead']}</td>"
        f"<td>{_e(_desfecho(x['lead']))}{'' if x['n_lead'] else ' - <i>lead não respondeu</i>'}</td></tr>"
        for i, x in enumerate(linhas, 1))
    blocos = []
    for i, x in enumerate(linhas, 1):
        l, f = x['lead'], x['lead'].get('ficha') or {}
        doc = l.get('doc') or {}
        ficha = ' | '.join(filter(None, [
            f"Empresa: {f.get('empresa')}" if f.get('empresa') else '',
            f"Cidade: {f.get('cidade')}" if f.get('cidade') else '',
            f"Saída: {f.get('saida_mes_ano')}" if f.get('saida_mes_ano') else '',
            f"Tipo de saída: {f.get('tipo_saida')}" if f.get('tipo_saida') else '',
            f"Vínculo: {f.get('vinculo')}" if f.get('vinculo') else '',
            f"Função: {f.get('funcao')}" if f.get('funcao') else '',
            f"Já tem processo: {f.get('ja_tem_processo')}" if f.get('ja_tem_processo') else '',
        ]))
        conversa = ''.join(
            f"<div class='m {m['quem']}'><span>{m['quando']:%H:%M} {'IA' if m['quem'] == 'ia' else 'Lead' if m['quem'] == 'lead' else 'Equipe'}</span>"
            f"{_e(m['texto']).replace(chr(10), '<br>')}</div>" for m in x['msgs'])
        blocos.append(
            f"<h3>{i}. {_e(l.get('nome'))} <small>{_e(_fone(l.get('telefone')))}</small></h3>"
            f"<p><b>Desfecho:</b> {_e(_desfecho(l))}"
            + (' <b class=urg>URGENTE (prazo de 2 anos)</b>' if l.get('urgente') else '') + '</p>'
            + (f'<p><b>Ficha:</b> {_e(ficha)}</p>' if ficha else '')
            + (f"<p><b>Resumo da IA:</b> {_e(l.get('resumo'))}</p>" if l.get('resumo') else '')
            + (f"<p><b>Autentique:</b> link enviado em {_e(str(doc.get('enviado_em', ''))[:16].replace('T', ' '))}</p>"
               if doc.get('link') else '')
            + f"<p class=id>Card no Grape: {_e(l.get('ticket_id'))}</p>"
            f"<details><summary>Conversa na janela ({len(x['msgs'])} mensagens)</summary>{conversa}</details>")
    aviso = ''.join(f'<li>{_e(e)}</li>' for e in erros)
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<title>Relatório da IA de pré-atendimento - {dia:%d/%m/%Y}</title>
<style>body{{font-family:Verdana,sans-serif;font-size:13px;max-width:960px;margin:24px auto;color:#222;padding:0 12px}}
h1{{font-size:20px}}table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #ccc;padding:5px 7px;text-align:left;vertical-align:top}}
th{{background:#f0f0f0}}h3{{margin-top:28px;border-top:1px solid #ddd;padding-top:12px}}small{{color:#666;font-weight:normal}}
.m{{margin:4px 0;padding:5px 8px;border-radius:6px}}.m span{{display:block;font-size:11px;color:#666}}
.ia{{background:#eef4ff}}.lead{{background:#f4f4f4}}.equipe{{background:#fff4e0}}.urg{{color:#b00}}.id{{color:#888;font-size:11px}}</style>
</head><body>
<h1>Relatório da IA de pré-atendimento - {dia:%d/%m/%Y}</h1>
<p>Leads com quem a IA conversou de <b>{ini:%d/%m %H:%M}</b> até <b>{(fim - timedelta(minutes=1)):%d/%m %H:%M}</b>.
Gerado em {gerado:%d/%m/%Y %H:%M}. Só leitura: o relatório não muda nada no Grape.</p>
<h2>{len(linhas)} lead(s)</h2><ul>{resumo or '<li>Nenhuma conversa da IA na janela.</li>'}</ul>
{f'<table><tr><th>#</th><th>Lead</th><th>Telefone</th><th>IA falou</th><th>Msgs IA / lead</th><th>Desfecho</th></tr>{tabela}</table>' if linhas else ''}
{''.join(blocos)}
{f'<h3>Cards que não deu para ler</h3><ul>{aviso}</ul>' if erros else ''}
</body></html>"""


def gerar(dia=None, grape_mod=None):
    agora = datetime.now(TZ)
    dia = dia or agora.date()
    ini, fim, linhas, erros = coletar(dia, grape_mod)
    os.makedirs(DIR_SAIDA, exist_ok=True)
    caminho = os.path.join(DIR_SAIDA, f'relatorio_ia_{dia.isoformat()}.html')
    with open(caminho, 'w', encoding='utf-8') as fh:
        fh.write(html_relatorio(dia, ini, fim, linhas, erros, agora))
    print(f'Relatório {dia:%d/%m/%Y}: {len(linhas)} lead(s) com conversa da IA de {ini:%d/%m %H:%M} a 07:59.')
    for x in linhas:
        print(f"   {x['primeira']:%H:%M}  {(x['lead'].get('nome') or '')[:30]:<30} {_desfecho(x['lead'])}"
              f"{'' if x['n_lead'] else ' (não respondeu)'}")
    for e in erros:
        print(f'   NÃO LIDO: {e}')
    print(caminho)
    return caminho


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description='Relatório da manhã da IA de pré-atendimento (só leitura)')
    ap.add_argument('--data', help='dia do relatório (AAAA-MM-DD); padrão: hoje')
    a = ap.parse_args()
    gerar(date.fromisoformat(a.data) if a.data else None)
