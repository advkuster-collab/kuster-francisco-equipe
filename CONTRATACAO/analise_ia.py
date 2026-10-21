"""
Analise da reuniao de fechamento pela IA (Claude).

1. triagem(): le a transcricao da ligacao/reuniao com o motorista e monta o
   RELATORIO DE TRIAGEM que vai para a advogada que revisa (vinculo, jornada,
   verbas candidatas, gatilhos de prescricao, gaps de prova, estrategia candidata).
2. qualificacao(): extrai os dados pessoais do cliente, com a regra de origem:
   documento oficial (CNH/RG) > cadastro do Closer > transcricao.

A resposta vem em JSON garantido por schema (structured outputs).
A IA nao decide estrategia nem protocola: tudo sai para revisao humana.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402,F401  (carrega .env e caminhos)

import ia  # noqa: E402  (NUCLEO)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from config.escritorio import CHECKLIST_DOCUMENTOS, ESCRITORIO  # noqa: E402

MODELO_TRIAGEM = os.getenv('MODELO_TRIAGEM', 'claude-opus-5')
MODELO_EXTRACAO = os.getenv('MODELO_EXTRACAO', 'claude-sonnet-5')
DNA = os.path.join(RAIZ, 'BASE_CONHECIMENTO', 'DNA_PECAS.md')

PONTOS_ATENCAO = [
    'Prescricao: a saida foi ha menos de 2 anos? (bienio para ajuizar)',
    'Periodo exigivel: so dao para cobrar os ultimos 5 anos de contrato',
    'O contrato foi registrado em CTPS do primeiro ao ultimo dia?',
    'Havia salario por fora, diaria ou comissao sem reflexo? (quanto, com que frequencia, como era pago)',
    'Como era controlada a jornada? (diario de bordo, rastreador, tacografo, app, nada)',
    'Tempo de espera para carga e descarga: quanto, com que frequencia, era pago?',
    'Intervalo intrajornada: conseguia parar 1 hora? Interjornada: 11 horas entre jornadas?',
    'Viagem de mais de 7 dias: teve o descanso semanal de 35 horas?',
    'Trabalhava domingos e feriados? Havia folga compensatoria?',
    'Fazia carga e descarga, amarracao de carga ou limpeza do caminhao? (acumulo de funcao)',
    'Transportava inflamavel ou tinha tanque suplementar? (periculosidade)',
    'Havia desconto de combustivel, avaria, multa, pneu ou carga faltante no pagamento?',
    'Pernoite na cabine: havia pagamento ou local adequado?',
    'FGTS foi depositado corretamente? Houve saque ou multa de 40% na saida?',
    'Ha testemunha que rodou no mesmo periodo e aceita depor?',
    'Local da prestacao x sede da empresa: qual a vara competente?',
]

def _s(desc=''):
    return {'type': 'string', 'description': desc} if desc else {'type': 'string'}


def _obj(props):
    return {'type': 'object', 'properties': props, 'required': list(props), 'additionalProperties': False}


def _lista(item):
    return {'type': 'array', 'items': item}


SCHEMA_TRIAGEM = _obj({
    'data_reuniao': _s('DD/MM/AAAA, ou vazio'),
    'closer': _s('quem conduziu a reuniao pelo escritorio, ou vazio'),
    'resumo_caso': _s('3 a 6 paragrafos em linguagem juridica formal, terceira pessoa'),
    'vinculo': _obj({
        'reclamada': _s('razao social ou nome como o cliente chamou a empresa'),
        'cnpj': _s(),
        'funcao': _s('motorista carreteiro, motorista de truck, ajudante etc.'),
        'admissao': _s('DD/MM/AAAA ou MM/AAAA'),
        'saida': _s('DD/MM/AAAA, MM/AAAA, ou vazio se ainda trabalha'),
        'motivo_saida': _s('pedido de demissao, dispensa sem justa causa, justa causa, ainda trabalha'),
        'registro_ctps': _s('registrado o periodo todo, parte do periodo, sem registro'),
        'ultimo_salario': _s('como foi dito (fixo, comissao, por km, por viagem)'),
        'salario_por_fora': _s('valor, frequencia e forma de pagamento, ou vazio'),
        'carga_e_rotas': _s('tipo de carga e por onde rodava'),
    }),
    'jornada': _obj({
        'horario_tipico': _s('como o cliente descreveu o dia a dia, incluindo dias por semana'),
        'controle': _s('diario de bordo, rastreador, tacografo, aplicativo, nenhum'),
        'tempo_espera': _s('quanto tempo parado para carga/descarga e se era pago'),
        'intervalos': _s('intrajornada, interjornada e o descanso de 35h em viagem longa'),
        'noturno_domingos': _s('trabalho noturno, domingos e feriados'),
        'pernoite': _s(),
    }),
    'verbas_candidatas': _lista(_obj({
        'verba': _s('ex.: horas extras, tempo de espera, intervalo, adicional noturno, DSR, '
                    'integracao do pago por fora, acumulo de funcao, descontos indevidos, FGTS'),
        'fundamento_fatico': _s('o que na fala do cliente sustenta esse pedido'),
        'prova_disponivel': _s('qual documento ou testemunha comprova'),
        'forca': {'type': 'string', 'enum': ['FORTE', 'MEDIA', 'FRACA']},
    })),
    'gatilhos': _lista(_obj({
        'gatilho': _s('fato que exige acao rapida'),
        'detalhe': _s(),
        'gravidade': {'type': 'string', 'enum': ['ALTA', 'MEDIA', 'BAIXA']},
    })),
    'gaps': _lista(_s('informacao ou documento que falta para seguir')),
    'pontos_atencao': _lista(_obj({
        'ponto': _s(),
        'resposta': {'type': 'string', 'enum': ['SIM', 'NAO', 'NAO INFORMADO']},
        'evidencia': _s('trecho curto da reuniao ou justificativa'),
    })),
    'estrategia_candidata': _obj({
        'acao': _s('reclamacao trabalhista, rescisao indireta, acao de cobranca de verbas etc.'),
        'vara_competente': _s('local da prestacao x sede da empresa, e por que'),
        'rito': _s('ordinario ou sumarissimo (valor da causa)'),
        'tutela_urgencia': _s('ha pedido urgente? (anotacao de CTPS, liberacao de FGTS, seguro desemprego)'),
        'prova_a_produzir': _s('o que precisa ser requerido: exibicao de documentos, pericia, testemunhas'),
        'valor_estimado': _s('faixa de valor da causa, se der para estimar com o que foi dito'),
        'observacao': _s(),
    }),
    'riscos': _lista(_s()),
    'pontos_fortes': _lista(_s()),
    'perguntas_onboarding': _lista(_s('pergunta para a reuniao de onboarding com o Gestor Juridico')),
    'documentos': _lista(_obj({
        'id': {'type': 'string', 'enum': [d['id'] for d in CHECKLIST_DOCUMENTOS]},
        'status': {'type': 'string', 'enum': ['JA ENTREGOU', 'VAI ENVIAR', 'NAO TEM', 'NAO FALADO']},
        'observacao': _s(),
    })),
    'honorarios': _obj({
        'entrada': _s('valor combinado de entrada/pro labore, ou vazio'),
        'parcelas': _s('forma de pagamento combinada, ou vazio'),
        'exito': _s('percentual ou regra de exito combinada, ou vazio'),
        'observacao': _s(),
    }),
    'trechos': _lista(_obj({'tema': _s(), 'trecho': _s('citacao literal curta da transcricao')})),
})

SCHEMA_QUALIFICACAO = _obj({k: _s() for k in (
    'nome', 'cpf', 'rg', 'orgao_emissor', 'data_nascimento', 'nacionalidade', 'estado_civil',
    'profissao', 'telefone', 'email', 'logradouro', 'numero', 'bairro', 'cidade', 'uf', 'cep',
    'conjuge_nome', 'conjuge_cpf', 'origem', 'indicante',
)} | {'observacoes': _s('divergencias entre as fontes, se houver')})


def _dna():
    if os.path.exists(DNA):
        with open(DNA, encoding='utf-8') as f:
            return f.read()
    return ''


def _chamar(modelo, sistema, conteudo, schema, max_tokens):
    return ia.json_por_schema(modelo, sistema, conteudo, schema, max_tokens)


def triagem(transcricao, texto_documentos='', cadastro=None):
    e = ESCRITORIO
    checklist = '\n'.join(f"- {d['id']}: {d['nome']}" for d in CHECKLIST_DOCUMENTOS)
    pontos = '\n'.join(f'- {p}' for p in PONTOS_ATENCAO)
    dna = _dna()
    sistema = f"""Voce e a analista juridica de triagem do {e['nome']} ({e['cidade']}/{e['uf']}), escritorio que atua em acoes trabalhistas de MOTORISTA PROFISSIONAL (caminhoneiro) contra transportadoras e embarcadores.

Seu trabalho substitui o preenchimento manual do RELATORIO DE TRIAGEM que o comercial entrega a advogada depois da ligacao de fechamento. O relatorio e o que permite montar a inicial sem precisar ligar de novo para o cliente. Regra do escritorio: as colunas de revisao e de inicial ficam vazias - conferencia diaria pela manha, sem prazo longo no CRM.

Regras:
- Use somente o que esta na transcricao, nos documentos e no cadastro. Nunca invente empresa, valor, data, horario, rota ou nome. Sem dado, deixe o campo vazio e registre a lacuna em "gaps".
- Valores, datas e horarios como foram ditos; se foram aproximados na fala ("mais ou menos umas 14 horas por dia"), diga que sao aproximados. Jornada aproximada e normal nesse tipo de caso: a prova vem depois.
- "gatilhos" sao fatos que pedem acao rapida: prescricao bienal perto de fechar, FGTS nao liberado, CTPS sem baixa, seguro desemprego travado, cliente ainda trabalhando e sofrendo represalia, testemunha prestes a sair da empresa.
- Em "verbas_candidatas", liste so o que os FATOS relatados sustentam, com a prova que existe hoje. Verba sem fato e sem prova nao entra: entra em "gaps".
- Responda cada ponto de atencao do fluxo do escritorio, nesta ordem:
{pontos}
- Em "documentos", classifique cada item do checklist do escritorio pelo que foi dito na reuniao:
{checklist}
- A estrategia e CANDIDATA: quem decide e a advogada que revisa. Aponte a tese que os fatos sustentam e o que ainda falta provar. Nao cite jurisprudencia nem sumula que nao esteja no material de referencia abaixo - se nao houver material, nao cite nenhuma.
- "trechos": ate 12 citacoes literais curtas da transcricao que sustentam os pontos principais.
- Escreva em portugues, linguagem formal, terceira pessoa, referindo-se ao cliente como "o Reclamante" ou "o Motorista".
"""
    if dna:
        sistema += f'\n<referencia_do_escritorio>\nPadrao de pecas e teses do escritorio (extraido das pecas reais):\n{dna}\n</referencia_do_escritorio>\n'

    conteudo = f'<transcricao_reuniao>\n{transcricao}\n</transcricao_reuniao>'
    if texto_documentos:
        conteudo += f'\n\n<documentos_do_cliente>\n{texto_documentos}\n</documentos_do_cliente>'
    if cadastro:
        conteudo += f'\n\n<cadastro_do_closer>\n{json.dumps(cadastro, ensure_ascii=False, indent=1)}\n</cadastro_do_closer>'
    conteudo += '\n\nMonte o Relatorio de Triagem deste caso.'
    return _chamar(MODELO_TRIAGEM, sistema, conteudo, SCHEMA_TRIAGEM, 32000)


def qualificacao(transcricao, texto_documentos='', cadastro=None):
    sistema = """Voce extrai a qualificacao completa de um cliente para contrato, procuracao e declaracao.
Fontes e prioridade:
1. Documento oficial (CNH, RG, certidao): nome completo, CPF, RG e orgao emissor, data de nascimento, nacionalidade.
2. Cadastro do Closer: telefone, e-mail, endereco, estado civil, profissao, origem e indicante.
3. Transcricao da reuniao: so para o que nao estiver nas fontes acima.
Nunca invente. Campo sem fonte fica vazio. Nome sempre completo, como no documento. CPF no formato 000.000.000-00, data DD/MM/AAAA, CEP 00000-000, UF com 2 letras.
Se as fontes divergirem (ex.: nome diferente no cadastro e na CNH), use o documento oficial e explique em "observacoes"."""
    conteudo = f'<transcricao_reuniao>\n{transcricao[:60000]}\n</transcricao_reuniao>'
    if texto_documentos:
        conteudo += f'\n\n<documentos_do_cliente>\n{texto_documentos}\n</documentos_do_cliente>'
    if cadastro:
        conteudo += f'\n\n<cadastro_do_closer>\n{json.dumps(cadastro, ensure_ascii=False, indent=1)}\n</cadastro_do_closer>'
    dados = _chamar(MODELO_EXTRACAO, sistema, conteudo, SCHEMA_QUALIFICACAO, 4000)

    # o cadastro do Closer manda nos dados de contato (o modelo pode ter lido errado)
    for campo in ('telefone', 'email', 'estado_civil', 'profissao', 'origem', 'indicante'):
        if cadastro and cadastro.get(campo):
            dados[campo] = cadastro[campo]
    return validar(dados)


# ============================================================
# VALIDACOES
# ============================================================

def cpf_valido(cpf):
    n = re.sub(r'\D', '', cpf or '')
    if len(n) != 11 or n == n[0] * 11:
        return False
    for i in (9, 10):
        soma = sum(int(n[j]) * ((i + 1) - j) for j in range(i))
        dig = (soma * 10) % 11 % 10
        if dig != int(n[i]):
            return False
    return True


def validar(dados):
    avisos = []
    cpf = dados.get('cpf', '')
    if cpf:
        n = re.sub(r'\D', '', cpf)
        if cpf_valido(cpf):
            dados['cpf'] = f'{n[:3]}.{n[3:6]}.{n[6:9]}-{n[9:]}'
        else:
            avisos.append(f'CPF {cpf} nao confere (digito verificador)')
            dados['cpf'] = f'{cpf} [CONFERIR]'
    cep = re.sub(r'\D', '', dados.get('cep', ''))
    if cep:
        dados['cep'] = f'{cep[:5]}-{cep[5:]}' if len(cep) == 8 else f"{dados['cep']} [CONFERIR]"
    for campo in ('nome', 'cpf', 'rg', 'estado_civil', 'profissao', 'logradouro', 'cidade', 'uf', 'cep'):
        if not dados.get(campo):
            avisos.append(f'sem {campo}')
    if dados.get('nome') and len(dados['nome'].split()) < 2:
        avisos.append('nome parece incompleto')
        dados['nome'] = f"{dados['nome']} [CONFERIR]"
    dados['_avisos'] = avisos
    return dados
