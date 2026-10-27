"""
Judicial - da pasta pronta ate a minuta na mesa da advogada.

    python JUDICIAL/main.py checklist "NOME DO CLIENTE"
    python JUDICIAL/main.py inicial  "NOME DO CLIENTE"
    python JUDICIAL/main.py inicial  --exemplo

A minuta NUNCA e protocolada pela automacao e NUNCA sai do escritorio: ela e
gravada na pasta do cliente (11 PECAS) e vira tarefa de revisao no ADVBOX.

TRAVA DO DNA: enquanto BASE_CONHECIMENTO/DNA_PECAS.md estiver vazio (o escritorio
ainda nao mandou as pecas-modelo), a minuta sai marcada como ESTRUTURA PROVISORIA,
sem jurisprudencia e com [CONFERIR] nos pontos de estilo. E de proposito: peca
de escritorio tem a cara do escritorio, e isso so vem das pecas reais dele.
"""
import argparse
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

import ia  # noqa: E402

sys.path.insert(0, ambiente.RAIZ)
sys.path.insert(0, os.path.join(ambiente.RAIZ, 'CONTRATACAO'))
from config.escritorio import CHECKLIST_DOCUMENTOS, ESCRITORIO, TITULAR  # noqa: E402

MODELO = os.getenv('MODELO_PECAS', 'claude-opus-5')
AVISO_PROVISORIO = (
    '>>> ESTRUTURA PROVISORIA <<<\n'
    'Esta minuta foi montada SEM as pecas-modelo do escritorio (BASE_CONHECIMENTO/DNA_PECAS.md vazio).\n'
    'Ela traz os fatos e os pedidos organizados, mas NAO tem o estilo nem a jurisprudencia do escritorio.\n'
    'Mande 2 ou 3 iniciais suas para docs/ONBOARDING.md e a proxima ja sai com a sua cara.\n'
)


def dna():
    return ambiente.ler_base('DNA_PECAS.md').strip()


def caso_do_cliente(nome):
    import pasta_cliente as pc
    base = os.path.join(pc.raiz_clientes(), pc.PASTA_AREA, pc.nome_pasta(nome))
    caso = pc.ler_caso(base)
    if not caso:
        raise SystemExit(f'Nao achei o caso.json em {pc.caminho_caso(base)}.\n'
                         'Rode antes: python CONTRATACAO/main.py novo ...')
    return base, caso


def cmd_checklist(args):
    base, caso = caso_do_cliente(args.cliente)
    triagem = caso.get('triagem') or {}
    status = {d['id']: d.get('status') for d in (triagem.get('documentos') or [])}
    print(f"\nCHECKLIST PARA A INICIAL - {caso.get('qualificacao', {}).get('nome', args.cliente)}")
    print('=' * 72)
    faltam = []
    for d in CHECKLIST_DOCUMENTOS:
        st = status.get(d['id'], 'NAO FALADO')
        marca = 'ok ' if st == 'JA ENTREGOU' else '-- '
        if st != 'JA ENTREGOU' and d['obrigatorio']:
            faltam.append(d['nome'])
        print(f"{marca}{d['nome']:<58} {st}")
    print()
    if faltam:
        print(f'FALTAM {len(faltam)} documento(s) obrigatorio(s) antes de montar a inicial:')
        for f in faltam:
            print(f'  - {f}')
    else:
        print('Documentacao completa. Pode gerar a minuta:')
        print(f'  python JUDICIAL/main.py inicial "{args.cliente}"')
    print()


SISTEMA = f"""Voce redige a MINUTA de reclamacao trabalhista de motorista profissional para o
{ESCRITORIO['nome']} ({ESCRITORIO['cidade']}/{ESCRITORIO['uf']}), que atua pelo RECLAMANTE.

Estrutura obrigatoria:
I - QUALIFICACAO DAS PARTES
II - DOS FATOS (contrato, funcao, rotina de viagem, jornada, forma de pagamento, saida)
III - DO DIREITO (um topico por verba pedida, na ordem de forca da prova)
IV - DOS PEDIDOS (lista numerada, com os reflexos de cada verba)
V - DO VALOR DA CAUSA
VI - DAS PROVAS E REQUERIMENTOS FINAIS (exibicao de documentos pela reclamada, testemunhas, pericia)

Regras invioláveis:
- Use SOMENTE os fatos do relatorio de triagem e da qualificacao. Nunca invente data, valor, horario,
  empresa, rota ou testemunha. Faltou dado? escreva [CONFERIR: o que falta] no lugar.
- Nao invente jurisprudencia, sumula ou OJ. Cite apenas o que estiver no material de referencia do
  escritorio. Se nao houver material, nao cite nenhuma e escreva [CONFERIR: jurisprudencia] no topico.
- Jornada relatada de forma aproximada entra como "em media", nunca como numero exato fingindo precisao.
- Nao calcule valor de condenacao. No valor da causa escreva [CONFERIR: calculo] se nao houver planilha.
- Portugues formal, terceira pessoa, periodos curtos. Sem adjetivo desnecessario e sem indignacao.
- Assinatura: a peca e subscrita apenas por BRUNA C. BUSARELLO, OAB/SC 34.761. Nenhum outro
  advogado no fecho ou no corpo da peca.
"""


def cmd_inicial(args):
    if args.exemplo:
        caso = {
            'qualificacao': {'nome': 'JOAO EXEMPLO DA SILVA', 'cpf': '000.000.000-00',
                             'profissao': 'motorista', 'cidade': 'Ituporanga', 'uf': 'SC'},
            'triagem': {
                'vinculo': {'reclamada': 'TRANSPORTES EXEMPLO LTDA', 'funcao': 'motorista carreteiro',
                            'admissao': '03/2020', 'saida': '03/2026', 'motivo_saida': 'dispensa sem justa causa',
                            'registro_ctps': 'registrado o periodo todo',
                            'ultimo_salario': 'R$ 2.100 na carteira', 'salario_por_fora': 'cerca de R$ 3.000/mes em pix',
                            'tipo_carga': 'carga geral', 'rotas': 'SC - SP'},
                'jornada': {'horario_tipico': 'saia as 4h e chegava por volta das 23h',
                            'dias_por_semana': '6', 'controle': 'rastreador da empresa',
                            'tempo_espera': 'ate 2 dias parado para descarregar, sem pagamento',
                            'intrajornada': 'comia dentro do caminhao', 'interjornada': 'nao informado',
                            'descanso_35h': 'nao informado', 'noturno': 'rodava de madrugada',
                            'domingos_feriados': 'trabalhava alguns domingos', 'pernoite': 'dormia na cabine'},
                'verbas_candidatas': [
                    {'verba': 'horas extras e reflexos', 'forca': 'FORTE',
                     'fundamento_fatico': 'jornada media de 19h em 6 dias por semana',
                     'prova_disponivel': 'rastreador da empresa (exibicao)'},
                    {'verba': 'tempo de espera', 'forca': 'FORTE',
                     'fundamento_fatico': 'ate 2 dias parado aguardando descarga, sem pagamento',
                     'prova_disponivel': 'canhotos e rastreador'},
                    {'verba': 'integracao do valor pago por fora', 'forca': 'MEDIA',
                     'fundamento_fatico': 'R$ 3.000 mensais por pix fora do holerite',
                     'prova_disponivel': 'extrato bancario'},
                ],
                'gaps': ['Nao informado se havia controle de intervalo', 'Testemunhas nao levantadas'],
            },
        }
        base = ambiente.pasta_saida('exemplo')
    else:
        base, caso = caso_do_cliente(args.cliente)

    referencia = dna()
    sistema = SISTEMA
    if referencia:
        sistema += f'\n<pecas_do_escritorio>\n{referencia}\n</pecas_do_escritorio>\n'
    else:
        sistema += ('\nNAO ha material de referencia do escritorio. Nao cite nenhuma jurisprudencia '
                    'e deixe [CONFERIR: jurisprudencia] em cada topico do direito.\n')

    conteudo = ('<qualificacao>\n' + json.dumps(caso.get('qualificacao', {}), ensure_ascii=False, indent=1) +
                '\n</qualificacao>\n\n<relatorio_de_triagem>\n' +
                json.dumps(caso.get('triagem', {}), ensure_ascii=False, indent=1) +
                '\n</relatorio_de_triagem>\n\nRedija a minuta da reclamacao trabalhista.')

    print('Gerando a minuta (pode levar alguns minutos)...\n')
    texto = ia.texto_longo(sistema, conteudo, modelo=MODELO, max_tokens=32000)
    if not referencia:
        texto = AVISO_PROVISORIO + '\n' + texto

    pasta = base if args.exemplo else os.path.join(base, '11 PECAS')
    os.makedirs(pasta, exist_ok=True)
    nome = f"inicial_{datetime.now().strftime('%Y%m%d_%H%M')}.md"
    destino = os.path.join(pasta, nome)
    with open(destino, 'w', encoding='utf-8') as f:
        f.write(texto)
    print(f'Minuta gravada em:\n  {destino}\n')
    pendencias = texto.count('[CONFERIR')
    if pendencias:
        print(f'{pendencias} ponto(s) marcado(s) com [CONFERIR] para a revisao.')
    print(f'Revisao: {TITULAR["nome"]} / Dra. Bruna. A automacao nao protocola.')


def main():
    ap = argparse.ArgumentParser(description='Judicial', formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    sub = ap.add_subparsers(dest='comando', required=True)

    c = sub.add_parser('checklist', help='o que falta para montar a inicial')
    c.add_argument('cliente')
    c.set_defaults(func=cmd_checklist)

    i = sub.add_parser('inicial', help='minuta da reclamacao trabalhista')
    i.add_argument('cliente', nargs='?')
    i.add_argument('--exemplo', action='store_true')
    i.set_defaults(func=cmd_inicial)

    args = ap.parse_args()
    if args.comando == 'inicial' and not args.exemplo and not args.cliente:
        raise SystemExit('Informe o nome do cliente, ou use --exemplo.')
    args.func(args)


if __name__ == '__main__':
    main()
