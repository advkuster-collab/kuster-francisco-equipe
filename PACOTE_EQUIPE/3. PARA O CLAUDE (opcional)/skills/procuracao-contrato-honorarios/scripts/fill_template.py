#!/usr/bin/env python3
"""Preenche um template .docx do escritório (timbre já embutido no cabeçalho/rodapé)
substituindo tokens {{PLACEHOLDER}} pelo conteúdo real do cliente/caso.

Cada placeholder nos templates desta skill foi criado como um único "run" do
Word, então uma simples substituição de texto por run é segura e não corrompe
a formatação nem o timbre (que vive em header1.xml/footer1.xml e não é tocado).

Uso:
    python3 fill_template.py <template.docx> <saida.docx> '<json com substituicoes>'

Exemplo:
    python3 fill_template.py assets/procuracao.docx saida/procuracao_joao.docx '{
        "{{NOME_OUTORGANTE}}": "JOÃO DA SILVA",
        "{{NACIONALIDADE}}": "brasileiro",
        "{{ESTADO_CIVIL}}": "casado",
        "{{PROFISSAO}}": "agricultor",
        "{{CPF}}": "000.000.000-00",
        "{{RG_SE_HOUVER}}": ", portador do RG n. 0.000.000",
        "{{ENDERECO_COMPLETO}}": "Rua Exemplo, n. 100, Centro, Ituporanga-SC, CEP 88400-000",
        "{{OBJETO_ESPECIFICO}}": "REPRESENTÁ-LO NA AÇÃO N. 0000000-00.2026.8.24.0035",
        "{{DATA_POR_EXTENSO}}": "06 de agosto de 2026"
    }'

Placeholders não encontrados no JSON permanecem no documento como {{...}} —
sempre confira o PDF renderizado antes de entregar, procurando por chaves
duplas que sobraram (indício de campo esquecido).
"""
import sys
import json
from docx import Document


def _replace_in_paragraphs(paragraphs, replacements):
    for p in paragraphs:
        for run in p.runs:
            for key, val in replacements.items():
                if key in run.text:
                    run.text = run.text.replace(key, val)


def fill(template_path, output_path, replacements):
    doc = Document(template_path)
    _replace_in_paragraphs(doc.paragraphs, replacements)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                _replace_in_paragraphs(cell.paragraphs, replacements)
    doc.save(output_path)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(1)
    template_path, output_path, replacements_json = sys.argv[1], sys.argv[2], sys.argv[3]
    replacements = json.loads(replacements_json)
    fill(template_path, output_path, replacements)
    print(f"Documento salvo em {output_path}")
