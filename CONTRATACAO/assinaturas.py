"""
Aviso de documento assinado no Autentique.

Cada link gerado para assinatura e registrado em SAIDA/assinaturas_autentique.json com o PDF de
destino (pasta do cliente) e, se houver, o card do ADVBOX. A rotina `assinaturas` consulta os
pendentes; quando um e assinado (ou recusado), baixa o PDF assinado para o destino e, com
--criar-tarefas, abre uma tarefa para o Dr. Alvaro no card do cliente.

    python CONTRATACAO/main.py assinatura-registrar <doc_id> "<pdf destino>" --nome "..." --cliente "..." [--card 123]
    python CONTRATACAO/main.py assinaturas                   (so mostra)
    python CONTRATACAO/main.py assinaturas --criar-tarefas   (baixa e avisa; e o que o Agendador roda)
"""
import json
import os
import sys
from datetime import datetime, timedelta

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, 'INTEGRACOES'))

REGISTRO = os.path.join(RAIZ, 'SAIDA', 'assinaturas_autentique.json')
ALVARO = 148502            # ADVBOX: ALVARO KÜSTER
TAREFA_INFORMACAO = 6480819  # ADVBOX: tipo de tarefa INFORMAÇÃO


def _ler():
    if not os.path.exists(REGISTRO):
        return []
    with open(REGISTRO, encoding='utf-8') as f:
        return json.load(f)


def _gravar(itens):
    os.makedirs(os.path.dirname(REGISTRO), exist_ok=True)
    with open(REGISTRO, 'w', encoding='utf-8') as f:
        json.dump(itens, f, ensure_ascii=False, indent=2)


def registrar(doc_id, destino, nome, cliente, card=None, tarefa_extra=None, sem_assinatura=None):
    """tarefa_extra: {'tipo': id do tipo de tarefa ADVBOX, 'texto': '...'} - tarefa a mais para o
    Dr. Alvaro no card, criada so quando o documento for ASSINADO (ex.: conferir e protocolar).
    sem_assinatura: lista de PDFs NAO assinados da procuracao, apagados quando a assinada chega
    (pedido do Dr. Alvaro, 18/12/2026). Sem a lista, procura na pasta do destino (_pdfs_sem_assinatura)."""
    itens = [i for i in _ler() if i['doc_id'] != doc_id]
    item = {'doc_id': doc_id, 'nome': nome, 'cliente': cliente, 'destino': destino,
            'card': card, 'situacao': 'PENDENTE', 'registrado_em': datetime.now().isoformat(timespec='seconds')}
    if tarefa_extra:
        item['tarefa_extra'] = tarefa_extra
    if sem_assinatura:
        item['sem_assinatura'] = list(sem_assinatura)
    itens.append(item)
    _gravar(itens)
    print(f'   OK  registrado: {nome} ({cliente})')


def _hora_brasilia(iso_utc):
    """'2026-11-03T18:05:29.000000Z' -> '03/11 às 15h05' (Brasilia, UTC-3, sem horario de verao)."""
    try:
        dt = datetime.strptime(iso_utc[:19], '%Y-%m-%dT%H:%M:%S') - timedelta(hours=3)
        return dt.strftime('%d/%m às %Hh%M')
    except (TypeError, ValueError):
        return ''


def _quando(doc, campo):
    for s in doc.get('signatures') or []:
        if (s.get('action') or {}).get('name') == 'SIGN' and s.get(campo):
            return _hora_brasilia(s[campo].get('created_at') or '')
    return ''


def _texto_aviso(item, situacao, quando, salvo):
    if situacao == 'RECUSADO':
        txt = (f"Documento RECUSADO no Autentique: {item['nome']}, por {item['cliente']}"
               f"{', em ' + quando if quando else ''}. Ver o motivo no Autentique.")
    else:
        txt = f"Documento assinado no Autentique: {item['nome']}, por {item['cliente']}{', em ' + quando if quando else ''}."
        txt += (f" PDF salvo na pasta do Drive de {item['cliente']}: {os.path.basename(item['destino'])}."
                if salvo else ' O PDF assinado NÃO foi baixado: baixar pelo Autentique.')
    return txt.replace(chr(92), '/')   # barra invertida corrompe o texto da tarefa


def _e_procuracao(item):
    return 'procura' in (item.get('nome') or '').lower()


def _pdfs_sem_assinatura(item, salvo):
    """PDFs da procuracao SEM assinatura que podem sair da pasta quando a assinada chega.
    So para procuracao (pedido do Dr. Alvaro, 18/12/2026). Os registrados em 'sem_assinatura' valem;
    sem registro, entram os PDFs da pasta do destino com PROCURA no nome e sem ASSINAD.
    O .docx nunca entra, nem o proprio PDF assinado."""
    if not _e_procuracao(item) or not salvo or not os.path.isfile(salvo) or os.path.getsize(salvo) == 0:
        return []
    salvo_abs = os.path.normcase(os.path.abspath(salvo))
    candidatos = item.get('sem_assinatura')
    if not candidatos:
        # mesmo numero da sequencia do assinado ("001. PROCURACAO - ASSINADA.pdf" -> "001. ..."):
        # outra procuracao do cliente ainda esperando assinatura nao e apagada
        pasta, nome_salvo = os.path.split(salvo)
        prefixo = nome_salvo.split('.')[0] + '.' if nome_salvo.split('.')[0].isdigit() else ''
        candidatos = [os.path.join(pasta, n) for n in os.listdir(pasta)
                      if n.lower().endswith('.pdf') and 'procura' in n.lower() and 'assinad' not in n.lower()
                      and n.startswith(prefixo)]
    return [c for c in candidatos
            if c.lower().endswith('.pdf') and os.path.isfile(c)
            and os.path.normcase(os.path.abspath(c)) != salvo_abs]


def verificar(criar_tarefas=False):
    import autentique
    itens = _ler()
    pendentes = [i for i in itens if i['situacao'] == 'PENDENTE']
    print(f'Assinaturas no Autentique: {len(pendentes)} pendente(s)')
    for item in pendentes:
        try:
            situacao, doc = autentique.situacao(item['doc_id'])
        except Exception as e:  # noqa: BLE001 - um documento com erro nao para os outros
            print(f"   ERRO {item['nome']}: {e}")
            continue
        if situacao == 'PENDENTE':
            print(f"   ...  aguardando: {item['nome']}")
            continue
        salvo = ''
        if situacao == 'ASSINADO' and item.get('destino'):
            salvo = autentique.baixar_assinado(item['doc_id'], item['destino'])
        quando = _quando(doc, 'signed' if situacao == 'ASSINADO' else 'rejected')
        texto = _texto_aviso(item, situacao, quando, salvo)
        sobras = _pdfs_sem_assinatura(item, salvo) if situacao == 'ASSINADO' else []
        print(f'   {situacao}: {texto}')
        if not criar_tarefas:
            for c in sobras:
                print(f'   (simulacao) apagaria o PDF sem assinatura: {c}')
            continue   # simulacao: continua PENDENTE para a rotina de verdade avisar
        apagados = []
        for c in sobras:
            try:
                os.remove(c)
                apagados.append(os.path.basename(c))
                print(f'   apagado o PDF sem assinatura: {c}')
            except OSError as e:
                print(f'   ERRO ao apagar {c}: {e}')
        if apagados:
            texto += ' Apagado o PDF sem assinatura: ' + ', '.join(apagados) + '.'
        if item.get('card'):
            import advbox_integration as advbox
            advbox.criar_publicacao(item['card'], TAREFA_INFORMACAO, [ALVARO], texto,
                                    from_id=str(ALVARO), start_date=datetime.now().strftime('%Y-%m-%d'))
            extra = item.get('tarefa_extra')
            if extra and situacao == 'ASSINADO':
                advbox.criar_publicacao(item['card'], extra['tipo'], [ALVARO], extra['texto'].replace(chr(92), '/'),
                                        from_id=str(ALVARO), start_date=datetime.now().strftime('%Y-%m-%d'))
        else:
            print('   (sem card do ADVBOX registrado: aviso so neste log)')
        item.update(situacao=situacao, avisado_em=datetime.now().isoformat(timespec='seconds'), pdf_assinado=salvo)
        _gravar(itens)   # grava a cada aviso: a API do ADVBOX nao exclui tarefa repetida
