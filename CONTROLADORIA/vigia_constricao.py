"""
Vigia de atos constritivos: le os autos de processos escolhidos e avisa o Dr. Alvaro no ADVBOX
quando aparece pedido ou ato contra os clientes ou o patrimonio deles.

Pedido do Dr. Alvaro (10/12/2026): seg a sex as 8h e as 14h (ou ao ligar o PC), olhar os
processos da lista e dizer se ele deve alertar os clientes. "Nao quero que passe algo por erro seu."
Nada vai ao cliente: a tarefa traz a analise, a recomendacao e uma sugestao de mensagem.

Niveis (uma tarefa por caso e por nivel em cada rodada; texto longo vira mais de uma tarefa):
  - CONSTRITIVO -> IMPORTANTE + URGENTE: Sisbajud, bloqueio, Renajud, Sniper, Infojud, CNIB, penhora,
    avaliacao, arresto, leilao, mandado, art. 828... no andamento (piso fixo, nao depende da IA), OU
    peticao da parte contraria cujo teor nao se le (sigilo: em regra pedido de bloqueio/penhora/remocao -
    regra dada por ele), OU a IA leu o teor e viu pedido/ato constritivo.
  - RELEVANTE -> IMPORTANTE: decisao, despacho, sentenca, impugnacao, documento da parte contraria.
    Decisao/despacho nunca some: se a IA nao ler o teor, vai como relevante "teor nao lido, conferir".
  - EXPEDIENTE (conclusos, certidao, remessa, prazo decorrido, publicacao) -> nao avisa.
  - Ato nosso (OAB do escritorio, ou a IA confirma que e nosso) -> nao avisa, salvo palavra constritiva.
  - Arquivo no padrao de nome do escritorio ("009 - Peticao ...", "003.1 - ...") -> nosso, nao avisa.
    Vale para o documento do SYNC e para o andamento de peticao sem teor: o PDPJ mostra o nome do
    arquivo mesmo antes de o SYNC baixar (alarme falso de 15/12/2026, Execucao Sicredi).

Seguranca contra "passar algo":
  - DUAS fontes por processo: autos do SYNC (autos_processo) + consulta em tempo real ao PDPJ
    (buscar_processos). Andamento que so aparece numa delas entra do mesmo jeito.
  - Conferencia de quantidade: se a lista copiada vier menor que o total informado pelo SYNC, a
    rodada daquele processo e tratada como falha (nada e marcado como visto).
  - QUALQUER falha (Claude deslogado, SYNC fora, processo desvinculado, IA sem resposta, ADVBOX recusou)
    vira tarefa IMPORTANTE + URGENTE "VIGIA COM FALHA" para o Dr. Alvaro (no maximo uma por dia), para
    ele conferir no eproc. So marca como visto o que foi avisado com sucesso.
  - O que ja foi visto fica em SAIDA/controladoria/vigia/vistos.json; ultima rodada boa em "_ultima_ok".

Leitura: Claude Code sem tela (`claude -p`) com o MCP do SYNC, liberado so para ler e ressincronizar.
A lista de processos NAO fica no codigo (o repositorio e publico): SAIDA/controladoria/vigia/processos.json:
    {"casos": [{"nome": "...", "card_advbox": 123, "destinatario": 148502,
                "clientes": "quem sao os clientes e o papel de cada um",
                "nossas_oabs": ["SC047188", "SC050186"],
                "processos": [{"numero": "0000000-00.0000.0.00.0000", "papel": "..."}]}]}

Uso:
  python CONTROLADORIA/main.py vigia                         so mostra o que faria
  python CONTROLADORIA/main.py vigia --criar-tarefas         cria as tarefas no ADVBOX
  python CONTROLADORIA/main.py vigia --desde 2026-12-01      1a rodada: analisa o que e novo desde a data
"""
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402

PASTA = os.path.join(ambiente.SAIDA, 'controladoria', 'vigia')
CONFIG = os.path.join(PASTA, 'processos.json')
VISTOS = os.path.join(PASTA, 'vistos.json')
TIPO_TAREFA = 'INFORMAÇÃO'
ITENS = 150
LIMITE_TEXTO = 3000

CONSTRITIVO = re.compile(
    r'sisbajud|bacenjud|teimosinha|bloqueio|renajud|sniper|infojud|cnib|indisponib|penhora|arresto|sequestro|'
    r'avalia[cç][aã]o|leil[aã]o|hasta|aliena[cç][aã]o (judicial|por iniciativa)|adjudica|remo[cç][aã]o|'
    r'mandado|art\.? ?828|averba[cç][aã]o premonit|constri|busca e apreens|deposit[aá]rio|imiss[aã]o na posse',
    re.I)
EXPEDIENTE = re.compile(
    r'conclusos|remessa|remetidos|certid[aã]o|decorrido prazo|prazo decorrido|expedida/certificada|'
    r'disponibilizado no djen|publicado no djen|autos inclu[ií]dos|juntada - guia|link para pagamento|'
    r'confirmada a intima|recebidos os autos|redistribu|distribu[ií]do|apensad|cancelamento de mov|'
    r'pesquisa de [oó]bitos|registro de pagamento|boleto|comunica[cç][aã]o eletr[oô]nica recebida',
    re.I)
DECISAO = re.compile(r'decis|senten|despacho|liminar|tutela|ato ordinat|determinad|julgad|homolog', re.I)
PETICAO = re.compile(r'juntada de peti|peti[cç][aã]o', re.I)
# Nome de arquivo no padrao do escritorio: "009 - Peticao ...", "003.1 - Documento ...", "003. Peticao ...".
# Tres digitos no inicio (anexos com .N). Nao pega "01 pet.pdf", "02_PROCURACAO.pdf" nem "gproc_....html".
# Alarme falso de 15/12/2026: peticao nossa (Edson Brunn, 11/12) sem teor no SYNC foi tratada como contraria.
ARQUIVO_NOSSO = re.compile(r'^\s*\d{3}(?:\.\d+)*\.?\s*(?:-\s*)?[A-Za-zÀ-ÿ]')


def arquivo_nosso(nome):
    return bool(ARQUIVO_NOSSO.match(str(nome or '')))


# ------------------------------------------------------------------ arquivos e chaves

def _ler(caminho, padrao):
    try:
        with open(caminho, encoding='utf-8-sig') as f:   # aceita arquivo salvo com BOM
            return json.load(f)
    except FileNotFoundError:
        return padrao


def _aviso_sem_caso(motivo):
    """Lista de processos ausente ou ilegivel: avisa no card interno do Dr. Alvaro (uma vez por dia)."""
    from config import equipe
    from config.equipe import CARGOS
    from advbox_integration import buscar_tipo_tarefa
    card = getattr(equipe, 'PROCESSO_INTERNO_DEPOSITOS', '')
    marca = os.path.join(PASTA, '_falha_config.txt')
    hoje = date.today().isoformat()
    if not card or _ler_txt(marca) == hoje:
        return
    texto = (f'VIGIA COM FALHA. A vigia de atos constritivos nao rodou: {motivo}. Nenhum processo esta sendo '
             f'vigiado ate corrigir o arquivo SAIDA/controladoria/vigia/processos.json.')
    ok, _ = criar_tarefa(card, CARGOS['TITULAR']['advbox_id'], buscar_tipo_tarefa(TIPO_TAREFA), texto, urgente=True)
    if ok:
        os.makedirs(PASTA, exist_ok=True)
        with open(marca, 'w', encoding='utf-8') as f:
            f.write(hoje)


def _ler_txt(caminho):
    try:
        with open(caminho, encoding='utf-8') as f:
            return f.read().strip()
    except FileNotFoundError:
        return ''


def _gravar(caminho, dados):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    tmp = caminho + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    os.replace(tmp, caminho)


def _utc(s):
    """Data em UTC ate o segundo: o SYNC grava em UTC e o PDPJ em -03:00; assim as duas batem."""
    s = str(s or '').strip()
    try:
        d = datetime.fromisoformat(s.replace('Z', '+00:00'))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return d.astimezone(timezone.utc).strftime('%Y-%m-%dT%H:%M:%S')
    except ValueError:
        return s[:19]


def _norm(s, n=60):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]', '', s)[:n]


def _chave(item):
    """Chave estavel: documento e intimacao pelo id; andamento pela data + inicio do texto."""
    tipo = item.get('tipo') or 'movimento'
    if item.get('id') and tipo in ('documento', 'intimacao'):
        return f"{tipo}|{item['id']}"
    return f"mov|{_utc(item.get('data'))}|{_norm(item.get('descricao') or item.get('nome'))}"


# ------------------------------------------------------------------ Claude + SYNC

def _claude(prompt, ferramentas, timeout=900):
    exe = shutil.which('claude') or os.path.join(os.getenv('APPDATA', ''), 'npm', 'claude.cmd')
    # Grupo de processos proprio e sem console: ao encerrar o MCP do SYNC, o Claude manda Ctrl+C ao grupo
    # do console; sem isso, no Agendador, o Ctrl+C derrubava esta rotina (codigo 0xC000013A, 10/12/2026).
    flags = 0
    if os.name == 'nt':
        flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    r = subprocess.run(
        [exe, '-p', '--model', 'sonnet', '--output-format', 'text', '--allowedTools', ','.join(ferramentas)],
        input=prompt, capture_output=True, text=True, encoding='utf-8', timeout=timeout, cwd=ambiente.RAIZ,
        creationflags=flags)
    saida = r.stdout or ''
    m = re.search(r'```(?:json)?\s*(.+?)```', saida, re.S)
    bruto = m.group(1) if m else saida
    ini = min([i for i in (bruto.find('{'), bruto.find('[')) if i >= 0] or [-1])
    fim = max(bruto.rfind('}'), bruto.rfind(']'))
    if r.returncode != 0 or ini < 0 or fim < ini:
        raise RuntimeError(f'Claude falhou (codigo {r.returncode}): {(saida or r.stderr)[:300]}')
    return json.loads(bruto[ini:fim + 1])


PROMPT_AUTOS = (
    'Use apenas as ferramentas do SYNC, para o processo {numero}:\n'
    '(1) ressincronizar_processo (se der erro ou limite, siga em frente);\n'
    '(2) autos_processo com integral=true, ordem="desc", itens={itens};\n'
    '(3) buscar_processos com tipo="processo" e valor="{numero}" (consulta em tempo real ao PDPJ).\n'
    'Responda SOMENTE com um JSON valido, sem texto antes ou depois, no formato:\n'
    '{{"total_autos": <campo total devolvido por autos_processo>, '
    '"autos": [{{"tipo": "...", "data": "...", "descricao": "...", "id": <id ou null>, "nome": "...", '
    '"tipo_documento": "...", "resumo": "..."}}], '
    '"pdpj": [{{"data": "...", "descricao": "..."}}], '
    '"pdpj_documentos": [{{"data_juntada": "...", "nome": "...", "tipo": "..."}}]}}\n'
    'Em "autos", TODOS os itens devolvidos por autos_processo, na mesma ordem. Em "pdpj", TODOS os movimentos '
    'devolvidos por buscar_processos. Em "pdpj_documentos", TODOS os documentos devolvidos por buscar_processos. Copie os campos exatamente como vieram (em intimacao, use o campo resumo). '
    'Nao resuma, nao omita, nao corrija nada. Se uma ferramenta der erro, devolva {{"erro": "<mensagem>"}}.'
)

PROMPT_ANALISE = (
    'Voce e assistente da controladoria de um escritorio de advocacia que DEFENDE os clientes abaixo. '
    'Tarefa: dizer, para cada ato novo, se ha pedido ou ato contra os clientes ou o patrimonio deles. '
    'Use apenas as ferramentas do SYNC para ler o teor (ler_documento com o id; autos_processo para achar o '
    'documento de um andamento; ressincronizar_processo se o documento ainda nao tiver texto). '
    'Nao invente: se nao conseguir ler o teor (sigilo, documento sem texto), diga teor_lido=false. '
    'O campo "arquivos" (quando houver) traz o nome dos arquivos juntados naquele andamento, visto no PDPJ.\n\n'
    'Clientes: {clientes}\nNossas OABs (ato nosso nao e ameaca): {oabs}\n\n'
    'Atos novos (JSON):\n{itens}\n\n'
    'Responda SOMENTE com JSON valido, UMA entrada para CADA ato recebido, no formato '
    '[{{"chave": "<chave recebida, copiada exatamente>", "categoria": "constritivo" | "relevante" | "expediente", '
    '"autor": "<quem praticou/peticionou, se souber>", "nossa": true | false, "teor_lido": true | false, '
    '"contra_quem": "<clientes ou bens atingidos, ou vazio>", "resumo": "<1 a 3 frases, objetivo>", '
    '"avisar_cliente": true | false, "motivo": "<por que avisar ou nao>", '
    '"mensagem_cliente": "<sugestao curta e simples para WhatsApp, sem juridiques; vazio se nao avisar>"}}]. '
    'constritivo = bloqueio, penhora, avaliacao, restricao, leilao, mandado, ou PEDIDO disso, contra cliente ou bem '
    'dele; peticao da parte contraria cujo teor nao se consegue ler tambem e constritivo. Na duvida entre '
    'constritivo e relevante, escolha constritivo. relevante = decisao, despacho, sentenca, impugnacao, juntada de '
    'documentos pela parte contraria, ou algo que mude a estrategia. expediente = so tramite sem conteudo. '
    'nossa=true so se tiver certeza de que o ato foi praticado pelo escritorio.'
)


def ler_processo(numero):
    """Devolve a lista de itens (autos do SYNC + andamentos do PDPJ que faltarem). Levanta erro se falhar."""
    r = _claude(PROMPT_AUTOS.format(numero=numero, itens=ITENS),
                ['mcp__sync__ressincronizar_processo', 'mcp__sync__autos_processo', 'mcp__sync__buscar_processos'])
    if not isinstance(r, dict) or r.get('erro'):
        raise RuntimeError((r or {}).get('erro') if isinstance(r, dict) else 'resposta fora do formato')
    autos_ = r.get('autos')
    if not isinstance(autos_, list):
        raise RuntimeError('lista de autos ausente')
    total = r.get('total_autos')
    if isinstance(total, int) and len(autos_) < min(total, ITENS):
        raise RuntimeError(f'lista incompleta: {len(autos_)} itens copiados, o SYNC informou {total}')
    itens = list(autos_)
    ja = {_chave(dict(i, tipo='movimento', id=None)) for i in autos_ if (i.get('tipo') or 'movimento') == 'movimento'}
    extras = 0
    for m in r.get('pdpj') or []:
        i = {'tipo': 'movimento', 'data': m.get('data'), 'descricao': m.get('descricao'), 'fonte': 'PDPJ'}
        if _chave(i) not in ja:
            itens.append(i)
            ja.add(_chave(i))
            extras += 1
    anexar_arquivos(itens, r.get('pdpj_documentos') or [])
    return itens, len(autos_), extras


def anexar_arquivos(itens, docs_pdpj):
    """Junta a cada andamento de peticao os nomes dos arquivos que o PDPJ mostra juntados no mesmo segundo.
    O PDPJ traz o nome do arquivo mesmo quando o SYNC ainda nao baixou o documento."""
    por_hora = {}
    for d in docs_pdpj:
        if isinstance(d, dict) and d.get('nome'):
            por_hora.setdefault(_utc(d.get('data_juntada')), []).append(d['nome'])
    for i in itens:
        if (i.get('tipo') or 'movimento') == 'movimento' and PETICAO.search(i.get('descricao') or ''):
            nomes = por_hora.get(_utc(i.get('data')))
            if nomes:
                i['arquivos'] = nomes


def analisar(caso, itens):
    return _claude(PROMPT_ANALISE.format(clientes=caso.get('clientes', ''),
                                         oabs=', '.join(caso.get('nossas_oabs', [])),
                                         itens=json.dumps(itens, ensure_ascii=False, indent=1)),
                   ['mcp__sync__autos_processo', 'mcp__sync__ler_documento', 'mcp__sync__ressincronizar_processo'],
                   timeout=1500)


# ------------------------------------------------------------------ regra (piso) e texto

def _nossa(item, oabs):
    t = ((item.get('descricao') or '') + ' ' + (item.get('nome') or '')).upper().replace('/', '')
    return any(o in t for o in oabs)


def triagem(item, oabs):
    """Piso fixo, antes da IA: 'constritivo', 'peticao', 'nossa', 'analisar' ou 'expediente'."""
    tipo = item.get('tipo') or 'movimento'
    # Arquivo com nome no padrao do escritorio e peca nossa: "009 - Peticao Ordem da penhora" fala de
    # penhora, mas nao e ato contra o cliente. Vale para o documento ja baixado no SYNC e para o andamento
    # de peticao cujos arquivos (vistos no PDPJ) sao todos nossos. Palavra constritiva no TEXTO do
    # andamento continua mandando (piso abaixo).
    if tipo == 'documento' and arquivo_nosso(item.get('nome')):
        return 'nossa'
    arqs = item.get('arquivos') or []
    if (tipo == 'movimento' and arqs and all(arquivo_nosso(a) for a in arqs)
            and not CONSTRITIVO.search(item.get('descricao') or '')):
        return 'nossa'
    # o resumo da intimacao fica fora do piso: "nao assegurados por penhora" nao e ato constritivo
    t = ' '.join(str(item.get(k) or '') for k in ('descricao', 'nome', 'tipo_documento'))
    if CONSTRITIVO.search(t):
        return 'constritivo'
    if (item.get('tipo') or 'movimento') == 'movimento' and PETICAO.search(t) and not _nossa(item, oabs):
        return 'peticao'
    if item.get('tipo') in ('intimacao', 'documento'):
        return 'analisar'
    # tramite puro ("Conclusos para despacho", "Expedida intimacao - Despacho/Decisao") antes da regra de
    # decisao; a decisao em si vem como andamento proprio e como documento DESPACHO/DECISAO
    if EXPEDIENTE.search(t):
        return 'expediente'
    return 'analisar'   # decisao e o que nao se reconhece vao para a IA, nunca sao descartados


def classificar(i, a):
    """Junta o piso fixo com a analise da IA. Devolve 'constritivo', 'relevante' ou None (nao avisa)."""
    tri = i['triagem']
    if tri == 'constritivo':
        return 'constritivo'                       # palavra constritiva no andamento: sempre
    if not a:                                      # IA nao respondeu sobre este ato
        return 'constritivo' if tri == 'peticao' else 'relevante'
    if tri == 'peticao' and not a.get('teor_lido') and not a.get('nossa'):
        return 'constritivo'                       # regra do Dr. Alvaro: peticao contraria em sigilo
    if a.get('nossa'):
        return None
    cat = a.get('categoria')
    if cat == 'constritivo':
        return 'constritivo'
    if cat == 'relevante':
        return 'relevante'
    t = ' '.join(str(i.get(k) or '') for k in ('descricao', 'nome', 'tipo_documento'))
    if DECISAO.search(t) or i.get('tipo') in ('intimacao', 'documento') and not a.get('teor_lido'):
        return 'relevante'                         # decisao ou documento sem teor lido nunca some
    return None


def _limpa(s, n=600):
    s = re.sub(r'\s+', ' ', str(s or '')).replace('\\', '/').strip()
    return s if len(s) <= n else s[:n - 3] + '...'


def _linha(a):
    linha = f"[{a['processo']}] {a['data'][:10]} - {_limpa(a['descricao'], 160)}. {_limpa(a['resumo'], 450)}"
    if a.get('contra_quem'):
        linha += f" Contra: {_limpa(a['contra_quem'], 150)}."
    linha += f" Avisar cliente: {'SIM' if a.get('avisar_cliente') else 'nao'}"
    linha += f" ({_limpa(a.get('motivo'), 220)})." if a.get('motivo') else '.'
    if a.get('avisar_cliente') and a.get('mensagem_cliente'):
        linha += f" Sugestao de mensagem: {_limpa(a['mensagem_cliente'], 450)}"
    return linha


def textos_tarefa(caso, nivel, achados):
    """Uma ou mais tarefas: nenhum ato e cortado do texto."""
    titulo = 'ALERTA - ato ou pedido constritivo' if nivel == 'constritivo' else 'Novidade relevante'
    blocos, atual = [], []
    for a in achados:
        ln = _linha(a)
        if atual and len('\n'.join(atual + [ln])) > LIMITE_TEXTO - 200:
            blocos.append(atual)
            atual = []
        atual.append(ln)
    if atual:
        blocos.append(atual)
    out = []
    for k, b in enumerate(blocos, 1):
        parte = f' - parte {k}/{len(blocos)}' if len(blocos) > 1 else ''
        out.append(f"{titulo} ({caso.get('nome', '')}){parte}. Vigia automatica, conferir nos autos.\n" + '\n'.join(b))
    return out


def criar_tarefa(card, destinatario, tipo, texto, urgente):
    from advbox_integration import _request
    payload = {
        'lawsuits_id': str(card),
        'start_date': date.today().isoformat(),
        'from': str(destinatario),
        'guests': [str(destinatario)],
        'tasks_id': str(tipo),
        'comments': texto,
        'important': True,
    }
    if urgente:
        payload['urgent'] = True
    try:
        r = _request('POST', '/posts', json_data=payload)
    except Exception as e:
        print(f'   ADVBOX recusou: {e}')
        return False, None
    return bool(r and r.get('success')), (r or {}).get('posts_id')


# ------------------------------------------------------------------ rotina

def executar(criar=False, desde=None):
    try:
        sys.stdout.reconfigure(line_buffering=True)   # log linha a linha: se cair, mostra onde parou
    except Exception:
        pass
    print(f'=== VIGIA DE ATOS CONSTRITIVOS (SYNC + PDPJ -> ADVBOX) {datetime.now():%d/%m/%Y %H:%M} ===')
    print('Modo: CRIA TAREFAS' if criar else 'Modo: so mostra (sem --criar-tarefas nada e criado)')
    if criar and not ambiente.tem_credencial('ADVBOX_API_TOKEN'):
        print('Sem ADVBOX_API_TOKEN no config/.env. Nada feito.')
        return 1
    try:
        cfg = _ler(CONFIG, None)
        if cfg is None:
            raise ValueError(f'arquivo {CONFIG} nao encontrado')
        casos = cfg.get('casos') or []
        if not casos or not all(c.get('card_advbox') and c.get('destinatario') and c.get('processos') for c in casos):
            raise ValueError('lista de casos vazia ou caso sem card_advbox, destinatario ou processos')
    except Exception as e:
        print(f'FALHA na lista de processos: {e}')
        if criar:
            _aviso_sem_caso(_limpa(e, 300))
        return 1
    try:
        vistos = _ler(VISTOS, {})
    except ValueError as e:
        # arquivo de vistos corrompido: NAO recomeca do zero em silencio (isso esconderia atos)
        print(f'FALHA: {VISTOS} ilegivel ({e}). Corrigir ou apagar o arquivo e rodar com --desde.')
        if criar:
            _aviso_sem_caso(f'arquivo de controle vistos.json ilegivel ({_limpa(e, 150)})')
        return 1
    tipo = None
    if criar:
        from advbox_integration import buscar_tipo_tarefa
        tipo = buscar_tipo_tarefa(TIPO_TAREFA)
        if not tipo:
            print(f'PARADO: tipo de tarefa "{TIPO_TAREFA}" nao encontrado no ADVBOX.')
            return 1

    falhas = []          # (caso, mensagem)
    for caso in casos:
        oabs = [o.upper().replace('/', '') for o in caso.get('nossas_oabs', [])]
        novos, chaves_caso = [], {}
        for p in caso.get('processos', []):
            n = p['numero']
            try:
                lista, n_autos, extras = ler_processo(n)
            except Exception as e:
                print(f'  {n}: FALHA na leitura: {e}')
                falhas.append((caso, f'{n}: nao foi possivel ler os autos ({_limpa(e, 200)})'))
                continue
            print(f'  {n}: {n_autos} itens do SYNC + {extras} andamento(s) so no PDPJ')
            ja = set(vistos.get(n, []))
            primeira = n not in vistos
            chaves_caso[n] = [_chave(i) for i in lista]
            for i in lista:
                k = _chave(i)
                if k in ja:
                    continue
                if primeira and (not desde or _utc(i.get('data'))[:10] < desde):
                    continue   # 1a rodada: o historico antigo so entra como "visto"
                i = dict(i, processo=n, papel=p.get('papel', ''), chave=k)
                i['triagem'] = triagem(i, oabs)
                novos.append(i)

        print(f"\n# {caso.get('nome')}: {len(novos)} ato(s) novo(s)")
        for i in novos:
            print(f"   {i['triagem']:<12} [{i['processo']}] {_utc(i.get('data'))[:16]} "
                  f"{_limpa(i.get('descricao') or i.get('nome') or i.get('resumo'), 110)}")

        para_ia = [i for i in novos if i['triagem'] not in ('expediente', 'nossa')]
        analise = {}
        if para_ia:
            try:
                resp = analisar(caso, [{k: i.get(k) for k in ('chave', 'processo', 'papel', 'tipo', 'data',
                                                               'descricao', 'nome', 'tipo_documento', 'resumo', 'id',
                                                               'arquivos')}
                                       for i in para_ia])
                analise = {a.get('chave'): a for a in resp if isinstance(a, dict)}
                sem = [i for i in para_ia if i['chave'] not in analise]
                if sem:
                    print(f'   AVISO: a IA nao respondeu sobre {len(sem)} ato(s); vao pelo piso fixo.')
            except Exception as e:
                print(f'   ERRO na analise pela IA: {e}. Vai pelo piso fixo.')
                falhas.append((caso, f'a analise pela IA falhou ({_limpa(e, 150)}); os atos foram avisados sem analise'))

        grupos = {'constritivo': [], 'relevante': []}
        for i in para_ia:
            a = analise.get(i['chave'], {})
            cat = classificar(i, a)
            if not cat:
                continue
            if a.get('resumo'):
                resumo = a['resumo']
            elif i['triagem'] == 'peticao':
                resumo = ('Peticao sem teor visivel (provavel sigilo) e sem autor do escritorio. Em regra e pedido de '
                          'bloqueio, penhora ou remocao de bens.')
            else:
                resumo = 'Teor nao analisado; conferir nos autos.'
            if i.get('fonte') == 'PDPJ':
                resumo += ' (andamento visto so no PDPJ, ainda nao no SYNC)'
            grupos[cat].append({
                'processo': i['processo'], 'data': _utc(i.get('data')),
                'descricao': i.get('descricao') or i.get('nome') or
                             ('Intimacao' if i.get('tipo') == 'intimacao' else i.get('tipo') or ''),
                'resumo': resumo, 'contra_quem': (a.get('contra_quem') or '').rstrip('. '),
                'avisar_cliente': a.get('avisar_cliente', cat == 'constritivo'),
                'motivo': a.get('motivo', ''), 'mensagem_cliente': a.get('mensagem_cliente', '')})

        ok_caso = True
        for nivel, achados in grupos.items():
            for texto in (textos_tarefa(caso, nivel, achados) if achados else []):
                print(f'\n   --- tarefa ({nivel}) ---\n   ' + texto.replace('\n', '\n   '))
                if criar:
                    ok, pid = criar_tarefa(caso['card_advbox'], caso['destinatario'], tipo, texto,
                                           urgente=(nivel == 'constritivo'))
                    print(f"   {'CRIADA' if ok else 'FALHOU'}" + (f' (tarefa {pid})' if pid else ''))
                    if not ok:
                        ok_caso = False
                        falhas.append((caso, f'o ADVBOX recusou a tarefa de {nivel}; os atos serao avisados de novo'))
        if criar and ok_caso:
            for n, ks in chaves_caso.items():
                vistos[n] = sorted(set(vistos.get(n, [])) | set(ks))

    # ---- falha nunca e silenciosa: tarefa urgente (no maximo uma por dia)
    hoje = date.today().isoformat()
    if falhas:
        print('\nFALHAS:\n  ' + '\n  '.join(m for _, m in falhas))
        if criar and vistos.get('_falha_avisada') != hoje:
            ok_todas = True
            for caso in {id(c): c for c, _ in falhas}.values():
                msgs = '; '.join(m for c, m in falhas if c is caso)
                texto = (f"VIGIA COM FALHA ({caso.get('nome', '')}). A vigia de atos constritivos nao conseguiu "
                         f"conferir tudo nesta rodada: {_limpa(msgs, 2000)}. Conferir os processos no eproc hoje. "
                         f"Ultima rodada completa: {vistos.get('_ultima_ok', 'nenhuma')}.")
                ok, pid = criar_tarefa(caso['card_advbox'], caso['destinatario'], tipo, texto, urgente=True)
                print(f"   aviso de falha {'CRIADO' if ok else 'NAO CRIADO'}" + (f' (tarefa {pid})' if pid else ''))
                ok_todas = ok_todas and ok
            if ok_todas:
                vistos['_falha_avisada'] = hoje
    elif criar:
        vistos['_ultima_ok'] = datetime.now().strftime('%d/%m/%Y %H:%M')
    if criar:
        _gravar(VISTOS, vistos)
    return 1 if falhas else 0


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[1])
    ap.add_argument('--criar-tarefas', action='store_true')
    ap.add_argument('--desde', help='1a rodada de um processo: analisa o que e novo desde AAAA-MM-DD')
    a = ap.parse_args()
    sys.exit(executar(criar=a.criar_tarefas, desde=a.desde))
