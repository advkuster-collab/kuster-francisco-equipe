"""
Comercial - do lead ate o contrato assinado.

    python COMERCIAL/main.py qualificar "ARQUIVO_COM_AS_MENSAGENS.txt"
    python COMERCIAL/main.py qualificar --exemplo
    python COMERCIAL/main.py transcrever "ligacao.mp3" [--salvar transcricao.txt]
    python COMERCIAL/main.py lead "Joao da Silva" 47999999999 [--etapa LIGACAO]
    python COMERCIAL/main.py painel
    python COMERCIAL/main.py mensagem 47999999999 "texto"   (--enviar para sair de verdade)

Pre-atendimento pela IA (lead novo em LIGAR - ver COMERCIAL/pre_atendimento.py):
    python COMERCIAL/main.py pre pendencias | simular [--fechamento] | painel
    python COMERCIAL/main.py pre rodar [--enviar]          (a VPS roda a cada minuto)
    python COMERCIAL/main.py pre unificar [--enviar]       (lead que ficou com 2 cards por causa do 9: deixa 1)

Follow-up automatico (POP 004 + banco 004.1 - ver COMERCIAL/followup.py):
    python COMERCIAL/main.py followup pendencias | painel
    python COMERCIAL/main.py followup rodar [--enviar]      (a VPS roda de 15 em 15 min)

Reativacao de lead (card movido para "Reativação do lead" no GrapeCRM - ver COMERCIAL/reativacao.py):
    python COMERCIAL/main.py reativacao varrer [--enviar]     acha a gravacao, resume e monta o plano
    python COMERCIAL/main.py reativacao painel
    python COMERCIAL/main.py reativacao aprovar <ticket_id> --por "NOME"
    python COMERCIAL/main.py reativacao rotina [--enviar]     manda as mensagens na hora certa
    python COMERCIAL/main.py reativacao vincular <ticket_id> "<gravacao>" [--enviar]
    python COMERCIAL/main.py reativacao exemplo

Lista quente para o trafego (publicos da Meta a partir do Grape - ver COMERCIAL/lista_quente.py):
    python COMERCIAL/main.py lista-quente [--enviar]      (rodar 1x por semana)

Depois que o cliente aceita, a contratacao segue em:
    python CONTRATACAO/main.py novo "TRANSCRICAO.txt" "CNH.pdf" --cadastro CADASTRO.txt
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ambiente.RAIZ, 'INTEGRACOES'))

import funil  # noqa: E402
import qualificacao  # noqa: E402


def cmd_qualificar(args):
    if args.exemplo:
        texto = qualificacao.EXEMPLO
        print('(exemplo: lead ficticio)')
    else:
        if not args.arquivo or not os.path.exists(args.arquivo):
            raise SystemExit('Informe o arquivo com as mensagens do lead, ou use --exemplo.')
        with open(args.arquivo, encoding='utf-8') as f:
            texto = f.read()
    transcricao = ''
    if args.transcricao and os.path.exists(args.transcricao):
        with open(args.transcricao, encoding='utf-8') as f:
            transcricao = f.read()
    q = qualificacao.qualificar(texto, transcricao)
    qualificacao.imprimir(q)
    if args.salvar:
        import json
        with open(args.salvar, 'w', encoding='utf-8') as f:
            json.dump(q, f, ensure_ascii=False, indent=2)
        print(f'Salvo em {args.salvar}')


def cmd_transcrever(args):
    import transcricao as t
    texto = t.transcrever(args.audio)
    print(texto)
    if args.salvar:
        with open(args.salvar, 'w', encoding='utf-8') as f:
            f.write(texto)
        print(f'\nSalvo em {args.salvar}')


def cmd_lead(args):
    reg, novo = funil.registrar(args.nome, args.telefone, args.etapa)
    print(('Lead criado: ' if novo else 'Lead atualizado: ') + f"{reg['nome']} -> {reg['etapa']}")


def cmd_mensagem(args):
    import whatsapp as wa
    if not args.enviar:
        print('--- previa (nada foi enviado) ---')
        print(f'Para: {wa.destino(args.telefone)}  (pelo GrapeCRM, numero do Comercial)')
        print(args.texto)
        print('\nPara enviar de verdade, repita o comando com --enviar')
        return
    if not wa.configurada('COMERCIAL'):
        raise SystemExit('WhatsApp nao configurado: ' + wa.motivo_nao_configurada('COMERCIAL'))
    ok, resp = wa.enviar_texto(args.telefone, args.texto, conta='COMERCIAL')
    print('Enviada.' if ok else f'NAO enviada: {resp}')


def cmd_reativacao(args):
    import reativacao as r
    if args.acao == 'varrer':
        r.varrer(args.enviar, args.incluir_existentes)
    elif args.acao == 'painel':
        r.painel()
    elif args.acao == 'aprovar':
        if not args.alvo or not args.por:
            raise SystemExit('Use: reativacao aprovar <ticket_id> --por "NOME"')
        r.aprovar(args.alvo, args.por, args.ciente_prazo)
    elif args.acao == 'rotina':
        r.rotina(args.enviar)
    elif args.acao == 'vincular':
        if not args.alvo or not args.arquivo:
            raise SystemExit('Use: reativacao vincular <ticket_id> "<arquivo da gravacao>"')
        r.vincular(args.alvo, args.arquivo, args.enviar)
    elif args.acao == 'exemplo':
        r.exemplo()


def cmd_pre(args):
    import pre_atendimento as p
    if args.acao == 'pendencias':
        p.pendencias()
    elif args.acao == 'simular':
        p.simular(fechamento=args.fechamento)
    elif args.acao == 'rodar':
        p.rodar(args.enviar)
    elif args.acao == 'painel':
        p.painel()
    elif args.acao == 'unificar':
        p.unificar_antigos(args.enviar)
    elif args.acao in ('pausar', 'retomar'):
        if not args.alvo:
            raise SystemExit(f'Use: pre {args.acao} <ticket_id>')
        p.pausar(args.alvo, voltar=args.acao == 'retomar')


def cmd_followup(args):
    import followup as f
    if args.acao == 'pendencias':
        f.pendencias()
    elif args.acao == 'rodar':
        f.rodar(args.enviar)
    elif args.acao == 'painel':
        f.painel(not args.simulacao)
    elif args.acao == 'parar':
        if not args.alvo:
            raise SystemExit('Use: followup parar <ticket_id>')
        f.parar(args.alvo)
    elif args.acao == 'agendar':
        if not args.alvo:
            raise SystemExit('Use: followup agendar <ticket_id> --etapa ARQ_MENSAL --dias 95 [--enviar]')
        f.agendar(args.alvo, args.etapa, args.dias, args.enviar)


def main():
    ap = argparse.ArgumentParser(description='Comercial', formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    sub = ap.add_subparsers(dest='comando', required=True)

    q = sub.add_parser('qualificar', help='classifica o lead e prepara a ligacao')
    q.add_argument('arquivo', nargs='?')
    q.add_argument('--transcricao', help='transcricao da ligacao, se ja houve')
    q.add_argument('--salvar', help='grava o resultado em JSON')
    q.add_argument('--exemplo', action='store_true', help='roda com um lead ficticio')
    q.set_defaults(func=cmd_qualificar)

    t = sub.add_parser('transcrever', help='transcreve a gravacao da ligacao')
    t.add_argument('audio')
    t.add_argument('--salvar')
    t.set_defaults(func=cmd_transcrever)

    l = sub.add_parser('lead', help='registra ou move o lead no funil')
    l.add_argument('nome')
    l.add_argument('telefone')
    l.add_argument('--etapa', default='LEAD', help=f"uma de: {', '.join(funil.ETAPAS)}")
    l.set_defaults(func=cmd_lead)

    p = sub.add_parser('painel', help='mostra o funil')
    p.set_defaults(func=lambda a: funil.painel())

    m = sub.add_parser('mensagem', help='manda mensagem pelo WhatsApp do Comercial (GrapeCRM)')
    m.add_argument('telefone')
    m.add_argument('texto')
    m.add_argument('--enviar', action='store_true')
    m.set_defaults(func=cmd_mensagem)

    r = sub.add_parser('reativacao', help='lead em "Reativação do lead": gravacao, resumo, plano e envio')
    r.add_argument('acao', choices=['varrer', 'painel', 'aprovar', 'rotina', 'vincular', 'exemplo'])
    r.add_argument('alvo', nargs='?', help='ticket_id (ou telefone, no aprovar)')
    r.add_argument('arquivo', nargs='?', help='gravacao (no vincular)')
    r.add_argument('--enviar', action='store_true', help='grava no CRM / manda as mensagens')
    r.add_argument('--por', help='quem revisou e aprovou o plano')
    r.add_argument('--ciente-prazo', action='store_true', help='aprova plano bloqueado pelo prazo de 2 anos')
    r.add_argument('--incluir-existentes', action='store_true',
                   help='na 1a execucao, processa tambem os cards que ja estavam na coluna')
    r.set_defaults(func=cmd_reativacao)

    pa = sub.add_parser('pre', help='pre-atendimento do caminhoneiro pela IA (lead novo em LIGAR)')
    pa.add_argument('acao', choices=['pendencias', 'simular', 'rodar', 'painel', 'pausar', 'retomar', 'unificar'])
    pa.add_argument('alvo', nargs='?', help='ticket_id (pausar/retomar)')
    pa.add_argument('--enviar', action='store_true', help='fala com o lead de verdade (sem: modo sombra)')
    pa.add_argument('--fechamento', action='store_true',
                    help='simular: testa o fechamento (honorarios, dados, procuracao) antes da aprovacao dos textos')
    pa.set_defaults(func=cmd_pre)

    fu = sub.add_parser('followup', help='follow-up automatico do POP 004 (banco 004.1)')
    fu.add_argument('acao', choices=['pendencias', 'rodar', 'painel', 'parar', 'agendar'])
    fu.add_argument('alvo', nargs='?', help='ticket_id (parar/agendar)')
    fu.add_argument('--etapa', default='ARQ_MENSAL', help='agendar: etapa do POP 004 (FLP1, FLP2, ..., ARQ_MENSAL)')
    fu.add_argument('--dias', type=int, default=95, help='agendar: dias ate o 1o contato')
    fu.add_argument('--enviar', action='store_true', help='manda de verdade (sem: simulacao, registro separado)')
    fu.add_argument('--simulacao', action='store_true', help='painel: mostra o registro da simulacao')
    fu.set_defaults(func=cmd_followup)

    lq = sub.add_parser('lista-quente', help='publicos da Meta (remarketing, clientes, exclusao) a partir do Grape')
    lq.add_argument('--enviar', action='store_true', help='cria/atualiza os publicos na Meta (sem: so os CSVs)')
    lq.set_defaults(func=lambda a: __import__('lista_quente').rodar(a.enviar))

    args = ap.parse_args()
    args.func(args)


if __name__ == '__main__':
    main()
