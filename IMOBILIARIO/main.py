"""
Produto QUITACAO DE FINANCIAMENTO IMOBILIARIO - IA de atendimento + agenda da closer.

    python IMOBILIARIO/main.py pendencias            o que falta para ligar o atendimento automatico
    python IMOBILIARIO/main.py simular --exemplo     conversa ficticia na tela (agenda ficticia)
    python IMOBILIARIO/main.py simular               voce faz o papel do lead, digitando
    python IMOBILIARIO/main.py horarios              proximos horarios livres da closer
    python IMOBILIARIO/main.py servidor              MODO SOMBRA: recebe lead real, responde so no log
    python IMOBILIARIO/main.py servidor --enviar     atendimento de verdade (exige pendencias zeradas)
    python IMOBILIARIO/main.py webhook https://SEU-SERVIDOR   aponta o numero do produto para o servidor
    python IMOBILIARIO/main.py painel                leads do produto por status
    python IMOBILIARIO/main.py conversa 4799...      conversa e ficha de um lead
    python IMOBILIARIO/main.py pausar 4799...        a equipe assume (a IA para de responder)
    python IMOBILIARIO/main.py retomar 4799...       devolve o lead para a IA
"""
import argparse
import json
import logging
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import agenda as ag  # noqa: E402
import atendente  # noqa: E402
import canais  # noqa: E402
import conversas  # noqa: E402
import whatsapp as wa  # noqa: E402
import google_agenda  # noqa: E402
from config.imobiliario import AGENDA, CLOSER, REUNIAO  # noqa: E402

EXEMPLO = [
    'Oi, vi o anúncio sobre quitar financiamento',
    'Rosângela. Meu marido faleceu em março e a casa é financiada na Caixa no nome de nós dois',
    'Ninguém falou nada de seguro. Continuo pagando 1.380 por mês, tá em dia',
    'Pode marcar sim',
    'a 2',
]


def _log(arquivo):
    os.makedirs(os.path.dirname(arquivo), exist_ok=True)
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s',
                        handlers=[logging.StreamHandler(), logging.FileHandler(arquivo, encoding='utf-8')])


# ------------------------------------------------------------------ pendencias

def pendencias():
    """(travas, avisos). Qualquer trava impede o servidor --enviar."""
    travas, avisos = [], []
    if not ambiente.tem_credencial('ANTHROPIC_API_KEY'):
        travas.append('ANTHROPIC_API_KEY no config/.env')
    if not wa.configurada(canais.CONTA):
        travas.append('WhatsApp do produto no GrapeCRM: ' + wa.motivo_nao_configurada(canais.CONTA))
    from config.whatsapp import EVENTO_GRAPE_CONFERIDO
    if not EVENTO_GRAPE_CONFERIDO:
        travas.append('Formato da mensagem recebida do GrapeCRM ainda nao conferido: '
                      'config/whatsapp.py -> EVENTO_GRAPE_CONFERIDO')
    if not google_agenda.configurado():
        travas.append(f"Google Agenda: rodar `python INTEGRACOES/google_agenda.py autorizar` com a conta "
                      f"{AGENDA['conta']}")
    else:
        try:
            autorizada = google_agenda.conta()
            if autorizada.lower() != AGENDA['conta'].lower():
                travas.append(f"Google Agenda autorizado com {autorizada}, mas a reuniao deve ir para "
                              f"{AGENDA['conta']}: apagar config/token_agenda.json e autorizar de novo")
        except Exception as e:
            travas.append(f'Google Agenda nao respondeu ({type(e).__name__}): autorizar de novo')
    if '@' not in CLOSER.get('email', ''):
        avisos.append('E-mail Google da Fernanda vazio: ela nao e convidada no evento '
                      '(config/imobiliario.py -> CLOSER["email"])')
    if not REUNIAO.get('confirmado'):
        travas.append('Fernanda confirmar janelas e duracao da reuniao: config/imobiliario.py -> REUNIAO, '
                      'depois "confirmado": True')
    if len(os.getenv('IMOBILIARIO_WEBHOOK_SEGREDO', '')) < 16:
        travas.append('IMOBILIARIO_WEBHOOK_SEGREDO no config/.env (texto aleatorio, 16+ caracteres)')
    if not CLOSER.get('whatsapp'):
        avisos.append('WhatsApp da Fernanda vazio: ela so recebe o aviso pelo Google Agenda '
                      '(sem aviso de urgencia no celular)')
    if REUNIAO.get('gratuita') is None:
        avisos.append('Reuniao gratuita ou nao? Enquanto nao definir, a IA nao fala de preco')
    return travas, avisos


def cmd_pendencias(args):
    travas, avisos = pendencias()
    if not travas:
        print('Nada travando: o atendimento automatico pode subir com --enviar.')
    for t in travas:
        print(f'  [TRAVA] {t}')
    for a in avisos:
        print(f'  [aviso] {a}')


# ------------------------------------------------------------------ simulacao

def cmd_simular(args):
    conversas.usar_pasta('simulacao')
    agenda = ag.AgendaGoogle(somente_leitura=True) if args.agenda_real else ag.AgendaFicticia()
    canal = canais.CanalTerminal()
    tel = '5547900000000'
    lead = conversas.carregar(tel, 'Lead de teste')
    if args.novo or args.exemplo:
        lead = {**conversas.carregar('0'), 'telefone': tel, 'nome_whatsapp': 'Lead de teste'}
    print('Simulacao - nada sai daqui. Agenda', 'real (so leitura)' if args.agenda_real else 'ficticia.')
    roteiro = list(EXEMPLO) if args.exemplo else None
    while True:
        if roteiro is not None:
            if not roteiro:
                break
            texto = roteiro.pop(0)
            print(f'\nLEAD > {texto}')
        else:
            try:
                texto = input('\nLEAD > ').strip()
            except (EOFError, KeyboardInterrupt):
                break
            if texto.lower() in ('sair', 'fim', ''):
                break
        conversas.registrar(lead, 'lead', texto)
        atendente.atender(lead, agenda, canal)
        if lead.get('modo') == 'HUMANO':
            print('\n(a IA passou para a equipe e parou de responder)')
            break
    print(f"\n--- ficha ({lead.get('status')}, {lead.get('temperatura')}) ---")
    print(atendente.resumo_lead(lead))


# ------------------------------------------------------------------ agenda

def cmd_horarios(args):
    if google_agenda.configurado():
        agenda, origem = ag.AgendaGoogle(somente_leitura=True), 'Google Agenda'
    else:
        agenda, origem = ag.AgendaFicticia(), 'agenda ficticia (Google Agenda nao autorizado)'
    opcoes = ag.opcoes(agenda, quantidade=args.quantos)
    print(f'Proximos horarios livres ({origem}):')
    for o in opcoes:
        print('  ', ag.descrever(o))


# ------------------------------------------------------------------ servidor

def cmd_servidor(args):
    segredo = os.getenv('IMOBILIARIO_WEBHOOK_SEGREDO', '')
    import servidor
    if args.enviar:
        travas, avisos = pendencias()
        if travas:
            print('Atendimento automatico TRAVADO. Falta:')
            for t in travas:
                print(f'  - {t}')
            raise SystemExit('\nPara testar sem falar com ninguem: rode sem --enviar (modo sombra).')
        for a in avisos:
            print(f'  [aviso] {a}')
        _log(os.path.join(ambiente.SAIDA, 'imobiliario', 'servidor.log'))
        agenda, canal = ag.AgendaGoogle(), canais.CanalWhatsApp()
    else:
        conversas.usar_pasta('sombra')
        _log(os.path.join(ambiente.SAIDA, 'imobiliario', 'sombra.log'))
        logging.getLogger('imobiliario').info(
            'MODO SOMBRA: nada e enviado ao lead e nenhuma reuniao e criada. Respostas so no log.')
        agenda = ag.AgendaGoogle(somente_leitura=True) if google_agenda.configurado() else ag.AgendaFicticia()
        canal = canais.CanalSombra()
        segredo = segredo or 'teste-local'
    servidor.rodar(agenda, canal, args.porta, segredo, servidor.sessao_do_produto())


def cmd_webhook(args):
    segredo = os.getenv('IMOBILIARIO_WEBHOOK_SEGREDO', '')
    if len(segredo) < 16:
        raise SystemExit('Defina IMOBILIARIO_WEBHOOK_SEGREDO no config/.env (16+ caracteres) antes.')
    url = args.url.rstrip('/') + f'/webhook/{segredo}'
    ok, resp = wa.configurar_webhook(url, conta=canais.CONTA)
    print('Webhook configurado.' if ok else f"Webhook: {resp.get('erro')}")


# ------------------------------------------------------------------ acompanhamento

def cmd_painel(args):
    leads = conversas.todos()
    if not leads:
        print('Nenhum lead do produto imobiliario ainda.')
        return
    print(f'\nQUITACAO DE FINANCIAMENTO - {len(leads)} leads')
    print('=' * 78)
    for st in conversas.STATUS:
        do_status = [l for l in leads if l.get('status') == st]
        if not do_status:
            continue
        print(f'\n{st} ({len(do_status)})')
        for l in sorted(do_status, key=lambda x: x.get('atualizado', '')):
            f = l.get('ficha') or {}
            nome = f.get('nome') or l.get('nome_whatsapp') or '-'
            extra = ''
            if l.get('reuniao', {}).get('inicio'):
                extra = ' -> ' + ag.descrever(datetime.fromisoformat(l['reuniao']['inicio']))
            if l.get('modo') == 'HUMANO':
                extra += '  [equipe]'
            if f.get('urgencia'):
                extra += '  URGENTE'
            print(f"   {nome[:24]:<24} {l['telefone']:<14} {f.get('tese', '-'):<15} "
                  f"{l.get('temperatura') or '-':<6}{extra}")
    print()


def cmd_conversa(args):
    lead = conversas.carregar(args.telefone)
    if not lead.get('historico'):
        raise SystemExit('Lead nao encontrado.')
    for h in lead['historico']:
        print(f"[{h['quando']}] {h['de'].upper():<6} {h['texto']}")
    print(f"\n--- {lead.get('status')} | modo {lead.get('modo')} ---")
    print(atendente.resumo_lead(lead))
    if args.json:
        print(json.dumps(lead, ensure_ascii=False, indent=2))


def _modo(telefone, modo):
    lead = conversas.carregar(telefone)
    if not lead.get('historico'):
        raise SystemExit('Lead nao encontrado.')
    lead['modo'] = modo
    if modo == 'IA' and lead.get('status') == 'HUMANO':
        lead['status'] = 'QUALIFICANDO'
    conversas.salvar(lead)
    print(f"{lead['telefone']}: agora quem responde e {'a IA' if modo == 'IA' else 'a equipe'}.")


def main():
    ap = argparse.ArgumentParser(description='Produto imobiliario', epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='comando', required=True)

    sub.add_parser('pendencias').set_defaults(func=cmd_pendencias)

    s = sub.add_parser('simular', help='conversa na tela, nada sai')
    s.add_argument('--exemplo', action='store_true', help='roteiro de lead ficticio')
    s.add_argument('--novo', action='store_true', help='comeca conversa do zero')
    s.add_argument('--agenda-real', action='store_true', help='usa livre/ocupado do Google Agenda (nao cria evento)')
    s.set_defaults(func=cmd_simular)

    h = sub.add_parser('horarios')
    h.add_argument('--quantos', type=int, default=6)
    h.set_defaults(func=cmd_horarios)

    sv = sub.add_parser('servidor', help='recebe o WhatsApp do produto')
    sv.add_argument('--porta', type=int, default=int(os.getenv('IMOBILIARIO_PORTA') or 8080))
    sv.add_argument('--enviar', action='store_true', help='atende de verdade (sem isto: modo sombra)')
    sv.set_defaults(func=cmd_servidor)

    w = sub.add_parser('webhook')
    w.add_argument('url', help='endereco publico do servidor, ex.: https://atendimento.dominio.com.br')
    w.set_defaults(func=cmd_webhook)

    sub.add_parser('painel').set_defaults(func=cmd_painel)

    c = sub.add_parser('conversa')
    c.add_argument('telefone')
    c.add_argument('--json', action='store_true')
    c.set_defaults(func=cmd_conversa)

    p = sub.add_parser('pausar')
    p.add_argument('telefone')
    p.set_defaults(func=lambda a: _modo(a.telefone, 'HUMANO'))

    r = sub.add_parser('retomar')
    r.add_argument('telefone')
    r.set_defaults(func=lambda a: _modo(a.telefone, 'IA'))

    args = ap.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
