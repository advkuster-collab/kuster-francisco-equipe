"""
Procuracao + contrato de honorarios (CH) do caminhoneiro, em UM documento, para a IA do
pre-atendimento mandar pelo Autentique (Dr. Alvaro, 23/11/2026).

Texto-base: Drive 19. DIGITAL > 001 - Campanha caminhoneiros > PROCURAÇÃO.docx, com as correcoes
aprovadas pelo Dr. Alvaro em 23/11/2026 (as mesmas da gestante):
  - gratuidade pelo art. 790, par. 3 e 4, da CLT e art. 99 do CPC (o modelo citava a Lei 1.060/50);
  - erros de digitacao corrigidos ("pragara", "larmente");
  - frase de que nada e cobrado antes (os honorarios so sao devidos se houver recebimento).

Campo sem dado sai como [PREENCHER ...] e TRAVA o envio.
"""
import os
import sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402,F401

from docx_kuster import VISUAL, docx_para_pdf, paragrafo, titulo  # noqa: E402
from config.escritorio import ESCRITORIO  # noqa: E402
from config.pre_atendimento import ADVOGADA, DADOS_PROCURACAO, HONORARIOS  # noqa: E402
from GESTANTE.contrato import EXTENSO, MESES, PENDENCIA, cpf_valido, formatar_cpf  # noqa: E402,F401

# Timbrado OFICIAL do escritorio (o do NUCLEO/docx_kuster ainda tem [CONFERIR] no rodape e nao pode ir
# num documento assinado pelo cliente).
TIMBRADO_OFICIAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                'PACOTE_EQUIPE', '1. TIMBRADO', 'Papel Timbrado K&F - em branco.docx')


def _documento_timbrado():
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Pt
    doc = Document(TIMBRADO_OFICIAL)
    corpo = doc.element.body
    for el in list(corpo):
        if el.tag != qn('w:sectPr'):
            corpo.remove(el)
    normal = doc.styles['Normal']
    normal.font.name = VISUAL['fonte']
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'), VISUAL['fonte'])
    normal.font.size = Pt(VISUAL['tamanho'])
    return doc


def _texto_inteiro(caminho_docx):
    """Corpo + cabecalho + rodape, para a trava de [PREENCHER]/[CONFERIR] valer no documento todo."""
    from docx import Document
    d = Document(caminho_docx)
    partes = [p.text for p in d.paragraphs]
    for s in d.sections:
        for bloco in (s.header, s.footer, s.first_page_header, s.first_page_footer):
            partes += [p.text for p in bloco.paragraphs]
    return '\n'.join(partes)


ROTULOS = {'nome_completo': 'Nome', 'cpf': 'CPF', 'logradouro': 'Endereço', 'bairro': 'Bairro',
           'cidade': 'Cidade', 'uf': 'Estado', 'cep': 'CEP'}


def formatar_cep(cep):
    d = ''.join(ch for ch in str(cep) if ch.isdigit())
    return f'{d[:5]}-{d[5:]}' if len(d) == 8 else cep


def faltando(dados):
    """Campos vazios, na ordem em que a IA pergunta. CPF com digito errado volta como 'cpf_invalido'."""
    falta = [c for c in DADOS_PROCURACAO if not str((dados or {}).get(c) or '').strip()]
    if 'cpf' not in falta and not cpf_valido(dados['cpf']):
        falta.insert(0, 'cpf_invalido')
    return falta


def endereco_texto(dados, pendencia=True):
    """'Rua X, 120, Centro, Ituporanga-SC, CEP 88400-000' (sem CEP quando ele nao veio)."""
    v = (lambda c: _v(dados, c)) if pendencia else (lambda c: str(dados.get(c) or '').strip())
    cep = str(dados.get('cep') or '').strip()
    return (f"{v('logradouro')}, {v('bairro')}, {v('cidade')}-{v('uf').upper()}"
            + (f', CEP {formatar_cep(cep)}' if cep else ''))


def resumo_para_conferir(dados):
    return '\n'.join([f"• Nome: {str(dados.get('nome_completo') or '').strip()}",
                      f"• CPF: {formatar_cpf(str(dados.get('cpf') or '').strip())}",
                      f'• Endereço: {endereco_texto(dados, pendencia=False)}'])


def _v(dados, campo):
    return str(dados.get(campo) or '').strip() or f'[PREENCHER {campo.upper()}]'


def clausulas(dados, data=None):
    d = data or date.today()
    p = HONORARIOS['percentual']
    extenso = f' ({EXTENSO[p]} por cento)' if p in EXTENSO else ''
    endereco = endereco_texto(dados)
    return {
        # sem nacionalidade e estado civil (Dr. Alvaro, 24/11/2026)
        'outorgante': (f"{_v(dados, 'nome_completo').upper()}, portador(a) do CPF nº {formatar_cpf(_v(dados, 'cpf'))}, "
                       f"residente e domiciliado(a) em {endereco}."),
        'outorgada': f"{ADVOGADA['nome'].upper()}, {ADVOGADA['qualificacao']}, com escritório na {ESCRITORIO['endereco']}.",
        'poderes': ('Por meio do presente instrumento particular de mandato, o(a) OUTORGANTE nomeia e constitui como '
                    'sua bastante procuradora a OUTORGADA, outorgando-lhe os poderes da cláusula "AD JUDICIA ET '
                    'EXTRA", bem como os ressalvados pelo art. 105 do CPC, podendo para tanto, afora os especiais, '
                    'tomar ciência da lavratura de termo de penhora, nomear preposto, acordar, discordar, transigir, '
                    'desistir, firmar compromisso, receber, levantar alvarás judiciais e dar quitação, descontar '
                    'honorários, requerer justiça gratuita, solicitar e retirar documentos, recorrer a quaisquer '
                    'instâncias e tribunais, defender os direitos e interesses do(a) outorgante, podendo para tanto '
                    'propor ou contestar ações, podendo ainda substabelecer o presente mandato, com ou sem reserva dos '
                    'poderes supramencionados. E, EM ESPECIAL, INGRESSAR COM RECLAMATÓRIA TRABALHISTA.'),
        'gratuidade': ('Outrossim, DECLARO, para os devidos fins, que não disponho de condições financeiras para arcar '
                       'com as custas processuais sem prejuízo do meu sustento e de minha família, razão pela qual '
                       'requeiro o deferimento da gratuidade da justiça, nos termos do art. 790, §§ 3º e 4º, da CLT '
                       'e do art. 99 do CPC, ciente de que a falsidade desta declaração importará na cobrança das '
                       'custas.'),
        'honorarios': ('O(A) OUTORGANTE pagará à OUTORGADA, a título de honorários advocatícios contratuais, o valor '
                       f"correspondente a {p}%{extenso} {HONORARIOS['base']}. Nenhum valor será cobrado "
                       'antecipadamente: os honorários só são devidos se houver recebimento de valores.'),
        'data': f"{ESCRITORIO['cidade']}-{ESCRITORIO['uf']}, {d.day} de {MESES[d.month - 1]} de {d.year}.",
    }


def gerar(dados, pasta_destino, pdf=True):
    """Gera o .docx (e o PDF). Devolve {'docx', 'pdf', 'pendencias', 'nome_documento', 'signatario'}."""
    c = clausulas(dados)
    doc = _documento_timbrado()
    # 11 pt e espaco 1,15: tudo, inclusive a linha de assinatura, cabe na 1a pagina
    tam, esp = 11, 1.15
    titulo(doc, 'Procuração e contrato de honorários')
    paragrafo(doc, c['outorgante'], rotulo='OUTORGANTE', tamanho=tam, espaco=esp)
    paragrafo(doc, c['outorgada'], rotulo='OUTORGADA', tamanho=tam, espaco=esp)
    for chave in ('poderes', 'gratuidade', 'honorarios'):
        paragrafo(doc, c[chave], recuo=True, tamanho=tam, espaco=esp)
    paragrafo(doc, c['data'], tamanho=tam, espaco=esp)
    paragrafo(doc, ' ', tamanho=tam, espaco=esp)
    paragrafo(doc, '_' * 45, tamanho=tam, espaco=esp)
    signatario = _v(dados, 'nome_completo').upper()
    paragrafo(doc, f"{signatario} - CPF {formatar_cpf(_v(dados, 'cpf'))}", tamanho=tam, espaco=esp)
    os.makedirs(pasta_destino, exist_ok=True)
    nome_documento = f'PROCURAÇÃO {signatario}'          # padrao do POP 003 (Autentique)
    saida = os.path.join(pasta_destino, f'{nome_documento}.docx')
    doc.save(saida)
    pendencias = sorted(set(PENDENCIA.findall(_texto_inteiro(saida))))
    return {'docx': saida, 'pdf': (docx_para_pdf(saida) or '') if pdf and not pendencias else '',
            'pendencias': pendencias, 'nome_documento': nome_documento, 'signatario': signatario}
