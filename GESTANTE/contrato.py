"""
Procuracao + contrato de honorarios (CH) em UM documento, como na campanha dos
caminhoneiros (Drive: 19. DIGITAL > 001 - Campanha caminhoneiros > PROCURACAO.docx).

Texto-base = o do escritorio, com tres ajustes (conferir no modelo do Drive
004 - Campanha gestantes > 006 - Modelos):
  - objeto especifico: reclamatoria pela garantia de emprego da gestante;
  - gratuidade pelo art. 790, par. 3 e 4, da CLT e art. 99 do CPC (o modelo antigo citava a Lei 1.060/50);
  - erros de digitacao do modelo corrigidos ("pragara", "larmente", "Senes").

Campo sem dado ou decisao pendente sai como [PREENCHER ...] e TRAVA o envio.
"""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402,F401

from docx_kuster import docx_para_pdf, novo_documento, paragrafo, titulo  # noqa: E402
from config.escritorio import ESCRITORIO  # noqa: E402
from config.gestante import ADVOGADA, HONORARIOS  # noqa: E402

PENDENCIA = re.compile(r'\[(?:PREENCHER|CONFERIR)[^\]]*\]')
MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro',
         'outubro', 'novembro', 'dezembro']
EXTENSO = {10: 'dez', 15: 'quinze', 20: 'vinte', 25: 'vinte e cinco', 30: 'trinta', 35: 'trinta e cinco',
           40: 'quarenta'}

# o que a IA precisa coletar para a procuracao
CAMPOS = {
    'nome': 'nome completo, como está no documento',
    'nacionalidade': 'ex.: brasileira',
    'estado_civil': '',
    'cpf': 'só números',
    'logradouro': 'rua/avenida e número',
    'bairro': '',
    'cidade': '',
    'uf': '',
    'cep': '',
    'empresa': 'nome da empresa (ex-empregadora), como a lead souber',
}
OBRIGATORIOS = ['nome', 'nacionalidade', 'estado_civil', 'cpf', 'logradouro', 'bairro', 'cidade', 'uf', 'cep']


def cpf_valido(cpf):
    d = [int(c) for c in str(cpf) if c.isdigit()]
    if len(d) != 11 or len(set(d)) == 1:
        return False
    for n in (9, 10):
        soma = sum(d[i] * (n + 1 - i) for i in range(n))
        if (soma * 10 % 11) % 10 != d[n]:
            return False
    return True


def formatar_cpf(cpf):
    d = ''.join(c for c in str(cpf) if c.isdigit())
    return f'{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}' if len(d) == 11 else cpf


def faltando(dados):
    """Campos obrigatorios vazios ou invalidos (CPF com digito errado conta como faltando)."""
    falta = [c for c in OBRIGATORIOS if not str(dados.get(c) or '').strip()]
    if dados.get('cpf') and not cpf_valido(dados['cpf']):
        falta.append('cpf (dígito não confere)')
    return falta


def _v(dados, campo):
    return str(dados.get(campo) or '').strip() or f'[PREENCHER {campo.upper()}]'


def endereco(dados):
    partes = [_v(dados, 'logradouro'), _v(dados, 'bairro'),
              f"{_v(dados, 'cidade')} - {_v(dados, 'uf').upper()}", f"CEP {_v(dados, 'cep')}"]
    return ', '.join(partes)


def texto_honorarios():
    p = HONORARIOS.get('percentual_exito')
    if not p:
        return '[PREENCHER PERCENTUAL DE HONORÁRIOS]'
    extenso = f' ({EXTENSO[p]} por cento)' if p in EXTENSO else ''
    return f'{p}%{extenso} {HONORARIOS["base"]}'


def clausulas(dados, data=None):
    from datetime import date
    d = data or date.today()
    empresa = str(dados.get('empresa') or '').strip()
    objeto = 'INGRESSAR COM RECLAMATÓRIA TRABALHISTA' + (f' EM FACE DE {empresa.upper()}' if empresa else '') + \
        ', EM DEFESA DA GARANTIA DE EMPREGO DA GESTANTE E DOS DEMAIS DIREITOS DECORRENTES DO CONTRATO DE TRABALHO.'
    sem_custo = (' Nenhum valor será cobrado antecipadamente: os honorários só são devidos se houver '
                 'recebimento de valores.' if HONORARIOS.get('sem_custo_inicial') else '')
    return {
        'outorgante': (f"{_v(dados, 'nome').upper()}, {_v(dados, 'nacionalidade').lower()}, "
                       f"{_v(dados, 'estado_civil').lower()}, portadora do CPF nº {formatar_cpf(_v(dados, 'cpf'))}, "
                       f"residente e domiciliada em {endereco(dados)}."),
        'outorgada': f"{ADVOGADA['nome'].upper()}, {ADVOGADA['qualificacao']}, com escritório na {ESCRITORIO['endereco']}.",
        'poderes': ('Por meio do presente instrumento particular de mandato, a OUTORGANTE nomeia e constitui como '
                    'sua bastante procuradora a OUTORGADA, outorgando-lhe os poderes da cláusula "AD JUDICIA ET '
                    'EXTRA", bem como os ressalvados pelo art. 105 do CPC, podendo para tanto, afora os especiais, '
                    'tomar ciência da lavratura de termo de penhora, nomear preposto, acordar, discordar, transigir '
                    '(art. 334, § 10, do CPC), desistir, firmar compromisso, receber, levantar alvarás judiciais e '
                    'dar quitação, descontar honorários, requerer justiça gratuita, solicitar e retirar documentos, '
                    'recorrer a quaisquer instâncias e tribunais, defender os direitos e interesses da outorgante, '
                    'podendo para tanto propor ou contestar ações, podendo ainda substabelecer o presente mandato, '
                    f'com ou sem reserva dos poderes supramencionados. E, EM ESPECIAL, {objeto}'),
        'gratuidade': ('Outrossim, DECLARO, para os devidos fins, que não disponho de condições financeiras para arcar '
                       'com as custas processuais sem prejuízo do meu sustento e de minha família, razão pela qual '
                       'requeiro o deferimento da gratuidade da justiça, nos termos do art. 790, §§ 3º e 4º, da CLT '
                       'e do art. 99 do CPC, ciente de que a falsidade desta declaração importará na cobrança das '
                       'custas.'),
        'honorarios': ('A OUTORGANTE pagará à OUTORGADA, a título de honorários advocatícios contratuais, o valor '
                       f'correspondente a {texto_honorarios()}.{sem_custo}'),
        'data': f"{ESCRITORIO['cidade']}-{ESCRITORIO['uf']}, {d.day} de {MESES[d.month - 1]} de {d.year}.",
    }


def gerar(dados, pasta_destino, pdf=True):
    """Gera o .docx (e o PDF) na pasta. Devolve {'docx', 'pdf', 'pendencias', 'nome_documento'}."""
    c = clausulas(dados)
    doc = novo_documento()
    titulo(doc, 'Procuração e contrato de honorários')
    paragrafo(doc, c['outorgante'], rotulo='OUTORGANTE')
    paragrafo(doc, c['outorgada'], rotulo='OUTORGADA')
    for chave in ('poderes', 'gratuidade', 'honorarios'):
        paragrafo(doc, c[chave], recuo=True)
    paragrafo(doc, c['data'])
    paragrafo(doc, ' ')
    paragrafo(doc, '_' * 45)
    paragrafo(doc, f"{_v(dados, 'nome').upper()} - CPF {formatar_cpf(_v(dados, 'cpf'))}")
    os.makedirs(pasta_destino, exist_ok=True)
    nome_cliente = str(dados.get('nome') or 'CLIENTE').strip().upper()
    nome_documento = f'PROCURAÇÃO {nome_cliente}'          # padrao do POP 003 (Autentique)
    saida = os.path.join(pasta_destino, f'{nome_documento}.docx')
    doc.save(saida)
    pendencias = sorted({p for t in c.values() for p in PENDENCIA.findall(t)})
    return {'docx': saida, 'pdf': docx_para_pdf(saida) if pdf and not pendencias else '',
            'pendencias': pendencias, 'nome_documento': nome_documento}
