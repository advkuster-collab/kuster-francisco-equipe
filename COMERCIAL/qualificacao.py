"""
Qualificacao do lead de motorista profissional pela IA.

Entra: o que o lead escreveu no WhatsApp (ou o resumo do anuncio) e, se ja houve
ligacao, a transcricao. Sai: um JSON com o que o comercial precisa saber antes de
ligar - se o caso tem causa, o que perguntar e o que ja da para pedir de documento.

A IA NAO recusa caso e NAO promete resultado: ela classifica e lista o que falta.
Quem decide se o escritorio pega o caso e o Dr. Alvaro.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402,F401

import ia  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from config.escritorio import ESCRITORIO  # noqa: E402

MODELO = os.getenv('MODELO_QUALIFICACAO', 'claude-sonnet-5')


def _s(d=''):
    return {'type': 'string', 'description': d} if d else {'type': 'string'}


SCHEMA = {
    'type': 'object',
    'additionalProperties': False,
    'required': ['nome', 'temperatura', 'resumo', 'vinculo', 'sinais', 'perguntas', 'documentos_pedir',
                 'riscos', 'proxima_acao'],
    'properties': {
        'nome': _s('como o lead se apresentou, ou vazio'),
        'temperatura': {'type': 'string', 'enum': ['QUENTE', 'MORNO', 'FRIO']},
        'resumo': _s('2 a 4 linhas: quem e, onde trabalhou, do que reclama'),
        'vinculo': {
            'type': 'object', 'additionalProperties': False,
            'required': ['empresa', 'funcao', 'periodo', 'saida', 'registrado'],
            'properties': {
                'empresa': _s(), 'funcao': _s(), 'periodo': _s(),
                'saida': _s('quando saiu, ou "ainda trabalha"'),
                'registrado': _s('sim, nao, parte do periodo, nao informado'),
            },
        },
        'sinais': {'type': 'array', 'items': {
            'type': 'object', 'additionalProperties': False,
            'required': ['sinal', 'base'],
            'properties': {
                'sinal': _s('ex.: jornada de 14h, espera nao paga, pagamento por fora, '
                            'sem intervalo, descontos, FGTS nao depositado'),
                'base': _s('o que o lead disse que indica isso'),
            }}},
        'perguntas': {'type': 'array', 'items': _s('pergunta objetiva para a ligacao')},
        'documentos_pedir': {'type': 'array', 'items': _s()},
        'riscos': {'type': 'array', 'items': _s('ex.: saida ha mais de 2 anos (prescricao), '
                                                'ja tem advogado, ja reclamou antes, era autonomo com MEI')},
        'proxima_acao': _s('o que o comercial faz agora, em uma frase'),
    },
}

SISTEMA = f"""Voce qualifica leads de acao trabalhista de MOTORISTA PROFISSIONAL para o {ESCRITORIO['nome']}.

O lead chega de anuncio ou indicacao e quase sempre fala pouco e com pressa - muitos escrevem da estrada.
Seu trabalho e preparar o comercial para a ligacao, nao fechar o caso.

Regras:
- Use so o que o lead disse. Nunca invente empresa, valor, data ou jornada. O que nao foi dito vira pergunta.
- Temperatura: QUENTE = saiu ha menos de 2 anos, descreve jornada ou pagamento irregular e quer resolver agora.
  MORNO = tem indicio mas falta dado essencial. FRIO = so curiosidade, ou fato claramente prescrito.
- "riscos" existe para proteger o escritorio: prescricao (saida ha mais de 2 anos), ja ter advogado
  constituido, acao anterior com o mesmo pedido, vinculo como agregado/MEI sem subordinacao.
- NUNCA diga que o caso nao e do escritorio e nunca estime valor de condenacao.
- Perguntas curtas, em portugues simples, do jeito que se pergunta a um caminhoneiro no telefone.
"""


def qualificar(texto_lead, transcricao=''):
    conteudo = f'<mensagens_do_lead>\n{texto_lead}\n</mensagens_do_lead>'
    if transcricao:
        conteudo += f'\n\n<transcricao_da_ligacao>\n{transcricao}\n</transcricao_da_ligacao>'
    conteudo += '\n\nQualifique este lead.'
    return ia.json_por_schema(MODELO, SISTEMA, conteudo, SCHEMA, 6000)


def imprimir(q):
    print(f"\n{q.get('nome') or 'Lead sem nome'}  [{q['temperatura']}]")
    print('-' * 70)
    print(q['resumo'])
    v = q.get('vinculo') or {}
    print(f"\nEmpresa: {v.get('empresa') or '[CONFERIR]'} | Funcao: {v.get('funcao') or '[CONFERIR]'}"
          f" | Periodo: {v.get('periodo') or '[CONFERIR]'}")
    print(f"Saida: {v.get('saida') or '[CONFERIR]'} | Registrado: {v.get('registrado') or '[CONFERIR]'}")
    if q.get('sinais'):
        print('\nSinais:')
        for s in q['sinais']:
            print(f"  - {s['sinal']}  ({s['base']})")
    if q.get('riscos'):
        print('\nAtencao:')
        for r in q['riscos']:
            print(f'  ! {r}')
    print('\nPerguntar na ligacao:')
    for i, p in enumerate(q.get('perguntas') or [], 1):
        print(f'  {i}. {p}')
    if q.get('documentos_pedir'):
        print('\nJa pedir:')
        for d in q['documentos_pedir']:
            print(f'  - {d}')
    print(f"\n=> {q.get('proxima_acao')}\n")


EXEMPLO = """[18:42] Boa tarde, vi o anuncio de voces
[18:42] trabalhei 6 anos de carreteiro numa transportadora aqui de Lages
[18:43] sai em marco desse ano, me mandaram embora
[18:44] eu rodava direto, saia 4 da manha e as vezes chegava meia noite
[18:45] tinha vez que ficava 2 dias esperando descarregar em Sao Paulo e nao pagavam nada por isso
[18:46] o salario era 2.100 na carteira e o resto vinha por fora, uns 3 mil de diaria no pix
[18:47] tem como voces verem se eu tenho direito a alguma coisa?
"""
