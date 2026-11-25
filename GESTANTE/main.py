"""
Produto GESTANTE - IA de atendimento, qualificacao, fechamento (Autentique) e cobranca de documentos.

    python GESTANTE/main.py pendencias            o que falta para ligar o atendimento automatico
    python GESTANTE/main.py simular --exemplo     conversa ficticia na tela (nada sai, nada e assinado)
    python GESTANTE/main.py simular               voce faz o papel da lead (/assinou e /doc <id> simulam)
    python GESTANTE/main.py modelo                gera a procuracao + CH com dados ficticios, para revisar
    python GESTANTE/main.py servidor              MODO SOMBRA: recebe lead real, responde so no log
    python GESTANTE/main.py servidor --enviar     atendimento de verdade (exige pendencias zeradas)
    python GESTANTE/main.py webhook https://SEU-SERVIDOR   aponta o numero do produto para o servidor
    python GESTANTE/main.py painel                leads por status (= colunas do CRM)
    python GESTANTE/main.py conversa 4799...      conversa, ficha e documentos de uma lead
    python GESTANTE/main.py pausar 4799...        a equipe assume (a IA para de responder)
    python GESTANTE/main.py retomar 4799...       devolve a lead para a IA
    python GESTANTE/main.py aprovar 4799...       manda o link da procuracao que esperava aprovacao
    python GESTANTE/main.py protocolado 4799... 0001234-56.2026.5.12.0000 [--enviar]
                                                  lanca no ADVBOX (cliente + processo) e move no CRM
"""
import argparse
import json
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import assinatura as ass  # noqa: E402
import atendente  # noqa: E402
import autentique  # noqa: E402
import canais  # noqa: E402
import contrato  # noqa: E402
import conversas  # noqa: E402
import crm  # noqa: E402
import whatsapp as wa  # noqa: E402
import pasta  # noqa: E402
from config.escritorio import VISUAL  # noqa: E402
from config.gestante import (ADVBOX, ADVOGADA, AVISOS, DOCUMENTOS, EXPLICACAO, FECHAMENTO,  # noqa: E402
                             HONORARIOS, PRODUTO)

EXEMPLO = [
    'Oi, vi o vídeo sobre gestante que pediu demissão',
    'Juliana. Pedi as contas em julho porque meu chefe vivia me pressionando depois que contei da gravidez',
    'Fiz só na empresa mesmo, assinei uma carta no RH. Tava com uns 3 meses',
    'Era carteira assinada sim, quase 2 anos, auxiliar de produção na Têxtil Exemplo Ltda',
    'Quero sim, como faço?',
    'Juliana Exemplo da Silva, brasileira, solteira, CPF 529.982.247-25, Rua das Flores 100, Centro, '
    'Ituporanga SC, 88400-000',
    'Isso, tá certo',
    '/assinou',
    '/doc pessoais', '/doc endereco', '/doc ctps', '/doc gravidez',
]
FICTICIO = {'nome': 'Juliana Exemplo da Silva', 'nacionalidade': 'brasileira', 'estado_civil': 'solteira',
            'cpf': '529.982.247-25', 'logradouro': 'Rua das Flores, 100', 'bairro': 'Centro',
            'cidade': 'Ituporanga', 'uf': 'SC', 'cep': '88400-000', 'empresa': 'Têxtil Exemplo Ltda'}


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
    if '[PREENCHER]' in PRODUTO['whatsapp']:
        travas.append('Numero do WhatsApp do produto: config/gestante.py -> PRODUTO["whatsapp"]')
    if not HONORARIOS.get('percentual_exito') or not HONORARIOS.get('confirmado'):
        travas.append('Honorarios: config/gestante.py -> HONORARIOS (percentual_exito e "confirmado": True)')
    if not ADVOGADA.get('confirmado'):
        travas.append('Advogada outorgada do produto: config/gestante.py -> ADVOGADA ("confirmado": True)')
    if not EXPLICACAO.get('confirmado'):
        travas.append('Textos que a IA usa para explicar a lei: config/gestante.py -> EXPLICACAO ("confirmado": True)')
    if not autentique.configurado():
        travas.append('AUTENTIQUE_TOKEN no config/.env (painel.autentique.com.br/perfil/api)')
    elif autentique.sandbox():
        travas.append('AUTENTIQUE_SANDBOX=0 no config/.env (com 1 o documento e de teste, sem validade)')
    raiz = os.getenv('PASTA_GESTANTE_RAIZ', '')
    if not raiz or not os.path.isdir(raiz):
        travas.append('PASTA_GESTANTE_RAIZ no config/.env apontando para ...\\004 - Campanha gestantes\\002 - Clientes '
                      '(Google Drive para computador aberto nesta maquina)')
    if len(os.getenv('GESTANTE_WEBHOOK_SEGREDO', '')) < 16:
        travas.append('GESTANTE_WEBHOOK_SEGREDO no config/.env (texto aleatorio, 16+ caracteres)')
    if not os.getenv('AUTENTIQUE_WEBHOOK_SEGREDO'):
        avisos.append('Webhook do Autentique nao cadastrado: a assinatura e conferida a cada 10 min (mais lento)')
    if not os.getenv('AUTENTIQUE_PASTA_GESTANTE'):
        avisos.append('AUTENTIQUE_PASTA_GESTANTE vazio: o documento nao vai para a pasta "PROC - GESTANTES"')
    if not AVISOS.get('equipe_whatsapp'):
        avisos.append('Ninguem recebe aviso no celular (config/gestante.py -> AVISOS): acompanhar pelo painel')
    if FECHAMENTO.get('sem_caso_sem_custo') is None:
        avisos.append('"Sem caso, sem custo?" nao definido: a IA nao fala disso')
    if not os.getenv('CRM_WEBHOOK_URL'):
        avisos.append('CRM_WEBHOOK_URL vazio: o card do CRM e movido a mao (o painel mostra a coluna)')
    if not VISUAL.get('timbrado_oficial'):
        avisos.append('Timbrado provisorio na procuracao (config/timbrado_modelo.docx)')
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
    os.environ['PASTA_GESTANTE_RAIZ'] = ambiente.pasta_saida('gestante', 'simulacao-clientes')
    if args.honorarios:
        HONORARIOS['percentual_exito'] = args.honorarios     # so nesta simulacao (nao grava no config)
    canal, assinatura = canais.CanalTerminal(), ass.AssinaturaFicticia()
    tel = '5547900000001'
    lead = conversas.carregar(tel, 'Lead de teste')
    if args.novo or args.exemplo:
        lead = {**conversas.carregar('0'), 'telefone': tel, 'nome_whatsapp': 'Lead de teste'}
    print('Simulacao - nada sai daqui. /assinou = assinou a procuracao; /doc <id> = mandou documento '
          f"({', '.join(d['id'] for d in DOCUMENTOS)}).")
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
        if texto == '/assinou':
            assinatura.assinados.add((lead.get('contrato') or {}).get('autentique_id'))
            atendente.assinou(lead, canal, assinatura, ativo=False)
            conversas.salvar(lead)
            continue
        if texto.startswith('/doc '):
            doc_id = texto.split(maxsplit=1)[1].strip()
            conversas.registrar(lead, 'lead', f'[a lead enviou image: {doc_id}]')
            lead.setdefault('documentos', {}).setdefault(doc_id, []).append('simulado.jpg')
            atendente.documento_recebido(lead, canal, {'documento': doc_id, 'legivel': True, 'observacao': '',
                                                       'arquivo': ''}, ativo=False)
        else:
            conversas.registrar(lead, 'lead', texto)
        atendente.atender(lead, canal, assinatura, ativo=False)
        if lead.get('modo') == 'HUMANO':
            print('\n(a IA passou para a equipe e parou de responder)')
            break
    print(f"\n--- ficha ({lead.get('status')}, {lead.get('temperatura')}) ---")
    print(atendente.resumo_lead(lead))
    if lead.get('contrato', {}).get('docx'):
        print(f"Procuracao gerada (simulacao): {lead['contrato']['docx']}")


def cmd_modelo(args):
    destino = ambiente.pasta_saida('gestante', 'modelo')
    r = contrato.gerar(FICTICIO, destino, pdf=args.pdf)
    print(f"Procuracao + CH (dados ficticios): {r['docx']}")
    if r['pdf']:
        print(f"PDF: {r['pdf']}")
    for p in r['pendencias']:
        print(f'  [TRAVA no documento] {p}')


# ------------------------------------------------------------------ servidor

def cmd_servidor(args):
    import servidor
    segredo = os.getenv('GESTANTE_WEBHOOK_SEGREDO', '')
    if args.enviar:
        travas, avisos = pendencias()
        if travas:
            print('Atendimento automatico TRAVADO. Falta:')
            for t in travas:
                print(f'  - {t}')
            raise SystemExit('\nPara testar sem falar com ninguem: rode sem --enviar (modo sombra).')
        for a in avisos:
            print(f'  [aviso] {a}')
        _log(os.path.join(ambiente.SAIDA, 'gestante', 'servidor.log'))
        canal, assinatura = canais.CanalWhatsApp(), ass.AssinaturaAutentique()
    else:
        conversas.usar_pasta('sombra')
        _log(os.path.join(ambiente.SAIDA, 'gestante', 'sombra.log'))
        logging.getLogger('gestante').info(
            'MODO SOMBRA: nada e enviado a lead, nenhum documento e criado. Respostas so no log.')
        canal, assinatura = canais.CanalSombra(), ass.AssinaturaFicticia()
        segredo = segredo or 'teste-local'
    servidor.rodar(canal, assinatura, args.porta, segredo, args.enviar, servidor.sessao_do_produto())


def cmd_webhook(args):
    segredo = os.getenv('GESTANTE_WEBHOOK_SEGREDO', '')
    if len(segredo) < 16:
        raise SystemExit('Defina GESTANTE_WEBHOOK_SEGREDO no config/.env (16+ caracteres) antes.')
    base = args.url.rstrip('/')
    ok, resp = wa.configurar_webhook(f'{base}/webhook/{segredo}', conta=canais.CONTA)
    print('Webhook do WhatsApp configurado.' if ok else f"Webhook do WhatsApp: {resp.get('erro')}")
    print('\nNo painel do Autentique (Desenvolvedor > Webhooks), cadastrar:\n'
          f'  URL:     {base}/autentique/{segredo}\n'
          '  Eventos: signature.accepted e document.finished\n'
          '  e copiar o segredo do webhook para AUTENTIQUE_WEBHOOK_SEGREDO no config/.env')


# ------------------------------------------------------------------ acompanhamento

def cmd_painel(args):
    leads = conversas.todos()
    if not leads:
        print('Nenhuma lead do produto gestante ainda.')
        return
    print(f"\nGESTANTE - {len(leads)} leads")
    print('=' * 86)
    for st in conversas.STATUS:
        do_status = [l for l in leads if l.get('status') == st]
        if not do_status:
            continue
        print(f'\n{st} -> CRM "{crm.coluna(st)}" ({len(do_status)})')
        for l in sorted(do_status, key=lambda x: x.get('atualizado', '')):
            f = l.get('ficha') or {}
            nome = (l.get('dados_procuracao') or {}).get('nome') or f.get('nome') or l.get('nome_whatsapp') or '-'
            extra = ''
            if st == 'AG_DOCS':
                extra = ' falta: ' + ', '.join(d['id'] for d in pasta.faltando(l))
            if l.get('modo') == 'HUMANO':
                extra += f"  [equipe: {(l.get('motivo_humano') or '')[:40]}]"
            if f.get('urgencia'):
                extra += '  URGENTE'
            print(f"   {nome[:24]:<24} {l['telefone']:<14} {f.get('cenario', '-'):<15} "
                  f"{l.get('temperatura') or '-':<6} prazo {atendente.prazo_restante(l) or '?':<4}{extra}")
    print()


def cmd_conversa(args):
    lead = conversas.carregar(args.telefone)
    if not lead.get('historico'):
        raise SystemExit('Lead nao encontrada.')
    for h in lead['historico']:
        print(f"[{h['quando']}] {h['de'].upper():<7} {h['texto']}")
    print(f"\n--- {lead.get('status')} | modo {lead.get('modo')} ---")
    print(atendente.resumo_lead(lead))
    print('\nDocumentos:\n' + pasta.situacao_documentos(lead))
    if args.json:
        print(json.dumps(lead, ensure_ascii=False, indent=2))


def _modo(telefone, modo):
    lead = conversas.carregar(telefone)
    if not lead.get('historico'):
        raise SystemExit('Lead nao encontrada.')
    lead['modo'] = modo
    if modo == 'IA' and lead.get('status') == 'HUMANO':
        lead['status'] = 'COLETANDO_DADOS' if lead.get('proposta_enviada') else 'QUALIFICANDO'
    conversas.salvar(lead)
    print(f"{lead['telefone']}: agora quem responde e {'a IA' if modo == 'IA' else 'a equipe'}.")


def cmd_aprovar(args):
    lead = conversas.carregar(args.telefone)
    if lead.get('status') != 'AGUARDANDO_APROVACAO':
        raise SystemExit(f"Lead em {lead.get('status')}: nada esperando aprovacao.")
    if pendencias()[0]:
        raise SystemExit('Pendencias abertas (rode `pendencias`): o link nao sai.')
    atendente.enviar_link(lead, canais.CanalWhatsApp(), ass.AssinaturaAutentique())
    conversas.salvar(lead)
    print(f"Link enviado. Status: {lead.get('status')}")


def cmd_protocolado(args):
    """POP 4: protocolada a inicial, cadastra no ADVBOX (cliente + processo) e move a lead."""
    lead = conversas.carregar(args.telefone)
    if lead.get('status') not in ('FAZER_INICIAL', 'AG_DOCS', 'HUMANO'):
        raise SystemExit(f"Lead em {lead.get('status')}: protocolado so depois da contratacao.")
    d = lead.get('dados_procuracao') or {}
    from config.equipe import CARGOS
    cliente = {'nome': d.get('nome', '').upper(), 'cpf': d.get('cpf', ''), 'telefone': lead['telefone'],
               'rua': d.get('logradouro', ''), 'bairro': d.get('bairro', ''), 'cidade': d.get('cidade', ''),
               'estado': d.get('uf', ''), 'cep': d.get('cep', ''), 'estado_civil': d.get('estado_civil', ''),
               'sexo': 'F'}
    processo = {'numero_processo': args.numero, 'pasta': d.get('nome', '')[:30], 'fase_advbox': ADVBOX['fase'],
                'notas': f"Produto gestante. Pasta: {lead.get('pasta')}\n{atendente.resumo_lead(lead)}"[:3000]}
    print(f"ADVBOX: cliente {cliente['nome']} | origem {ADVBOX['origem']} | processo {args.numero} | "
          f"fase {ADVBOX['fase']} | responsavel {CARGOS[ADVBOX['responsavel']]['nome']}")
    if not args.enviar:
        print('(nada enviado: rode com --enviar para cadastrar)')
        return
    if not ambiente.tem_credencial('ADVBOX_API_TOKEN'):
        raise SystemExit('ADVBOX_API_TOKEN vazio no config/.env.')
    from advbox_integration import buscar_id_por_nome, cadastrar_cliente, cadastrar_processo
    origem = buscar_id_por_nome('origins', ADVBOX['origem'])
    if not origem:
        raise SystemExit(f"Origem \"{ADVBOX['origem']}\" nao existe no ADVBOX: criar em Configuracoes > Origens.")
    usuario = CARGOS[ADVBOX['responsavel']]['advbox_id'] or None
    cli = cadastrar_cliente(cliente, user_id=usuario, origin_id=origem)
    if not cli or not cli.get('customers_id'):
        raise SystemExit('Cliente nao cadastrado no ADVBOX (ver mensagem acima).')
    proc = cadastrar_processo(cli['customers_id'], processo, user_id=usuario) or {}
    lead['advbox'] = {'cliente_id': cli['customers_id'], 'processo_id': proc.get('lawsuits_id'),
                      'numero': args.numero, 'em': conversas.agora()}
    lead['status'] = 'PROTOCOLADO'
    crm.mover(lead, atendente.resumo_lead(lead))
    conversas.salvar(lead)
    print('Lancado no ADVBOX. No CRM: mover para o SETOR OPERACIONAL e mandar a /protocolada.')


def main():
    ap = argparse.ArgumentParser(description='Produto gestante', epilog=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='comando', required=True)

    sub.add_parser('pendencias').set_defaults(func=cmd_pendencias)

    s = sub.add_parser('simular', help='conversa na tela, nada sai')
    s.add_argument('--exemplo', action='store_true', help='roteiro de lead ficticia')
    s.add_argument('--novo', action='store_true', help='comeca conversa do zero')
    s.add_argument('--honorarios', type=int, help='percentual so para testar o fluxo inteiro (ex.: 30)')
    s.set_defaults(func=cmd_simular)

    m = sub.add_parser('modelo', help='procuracao + CH com dados ficticios')
    m.add_argument('--pdf', action='store_true')
    m.set_defaults(func=cmd_modelo)

    sv = sub.add_parser('servidor', help='recebe o WhatsApp do produto e o Autentique')
    sv.add_argument('--porta', type=int, default=int(os.getenv('GESTANTE_PORTA') or 8081))
    sv.add_argument('--enviar', action='store_true', help='atende de verdade (sem isto: modo sombra)')
    sv.set_defaults(func=cmd_servidor)

    w = sub.add_parser('webhook')
    w.add_argument('url', help='endereco publico do servidor, ex.: https://gestante.dominio.com.br')
    w.set_defaults(func=cmd_webhook)

    sub.add_parser('painel').set_defaults(func=cmd_painel)

    c = sub.add_parser('conversa')
    c.add_argument('telefone')
    c.add_argument('--json', action='store_true')
    c.set_defaults(func=cmd_conversa)

    for nome, modo in (('pausar', 'HUMANO'), ('retomar', 'IA')):
        p = sub.add_parser(nome)
        p.add_argument('telefone')
        p.set_defaults(func=lambda a, modo=modo: _modo(a.telefone, modo))

    a = sub.add_parser('aprovar')
    a.add_argument('telefone')
    a.set_defaults(func=cmd_aprovar)

    pr = sub.add_parser('protocolado')
    pr.add_argument('telefone')
    pr.add_argument('numero', help='numero CNJ do processo')
    pr.add_argument('--enviar', action='store_true', help='cadastra de verdade no ADVBOX')
    pr.set_defaults(func=cmd_protocolado)

    args = ap.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
