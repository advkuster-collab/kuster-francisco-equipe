"""
GESTAO - painel diario do negocio (so leitura).

    python GESTAO/main.py painel              gera SAIDA/gestao/painel_gestao.html e abre no navegador
    python GESTAO/main.py painel --dias 60    janela maior (padrao 30 dias)
    python GESTAO/main.py painel --sem-abrir  so gera (usado pelo Agendador)
    python GESTAO/main.py painel --exemplo    dados ficticios, sem tocar em nenhum sistema

    python GESTAO/main.py escritorio          painel do ESCRITORIO (SAIDA/gestao/painel_escritorio.html):
                                              iniciais protocoladas, tarefas atrasadas, honorarios em atraso,
                                              entradas e saidas, carteira e atividade no ADVBOX, com filtro de
                                              periodo, advogado e digital x escritorio na propria pagina
        --meses 12        historico guardado (padrao em config/gestao.py)
        --refazer-cache   rele tambem os meses fechados (padrao: so os 2 ultimos)
        --sem-abrir       so gera
        --uma-vez-por-dia nao gera de novo se ja gerou hoje (usado pelo Agendador)
    python GESTAO/main.py acessos-login       abre o ADVBOX no Chrome para entrar uma vez (marcar "Lembrar-me");
                                              a sessao fica em %LOCALAPPDATA%\\KusterFrancisco\\advbox_perfil
    python GESTAO/main.py acessos             so baixa os Registros de acesso (Gestao do ADVBOX); o painel
                                              do escritorio ja faz isso sozinho

O que aparece:
  - leads por dia: contatos novos no GrapeCRM + leads do Meta Ads
  - campanhas: investimento, CTR, CPC, frequencia, leads, CPL por campanha e anuncio,
    comparacao com a semana anterior e leitura automatica (o que pausar, o que escalar)
  - contratos fechados: tarefa "CONTRATO DE HONORARIOS" concluida no ADVBOX + coluna Fechado do Grape
  - controladoria despachada: baixas de tarefa no ADVBOX por dia, pessoa e tipo + prazos do DJEN
  - tarefas atrasadas: por pessoa, por faixa de atraso e lista com busca

O HTML tem nome de cliente: fica em SAIDA/ (nao versionado). Nao publicar.
"""
import json
import os
import random
import sys
import webbrowser
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402,F401  (carrega .env e caminhos)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import coleta  # noqa: E402
import painel_html  # noqa: E402

PASTA = os.path.join(ambiente.SAIDA, 'gestao')


def _arg(nome, padrao=None):
    if nome in sys.argv:
        i = sys.argv.index(nome)
        if i + 1 < len(sys.argv):
            return sys.argv[i + 1]
    return padrao


def dados_exemplo(dias=30):
    rnd = random.Random(7)
    hoje = date.today()
    serie = [(hoje - timedelta(days=dias - 1 - n)).isoformat() for n in range(dias)]
    diario = {k: {'gasto': round(rnd.uniform(25, 60), 2), 'leads': rnd.randint(0, 4), 'impressoes': 2500,
                  'cliques': 40} for k in serie}
    camp = [
        {'campanha': 'CAMPANHA A | QUIZ', 'campanha_id': '1', 'status': 'ACTIVE', 'gasto': 600.0, 'impressoes': 40000,
         'alcance': 15000, 'cliques': 520, 'ctr': 1.3, 'cpc': 1.15, 'frequencia': 2.6, 'leads': 30, 'cpl': 20.0,
         'conversas': 0, 'formularios': 30, 'ult7': {'cpl': 18.0}},
        {'campanha': 'CAMPANHA B | CALCULADORA', 'campanha_id': '2', 'status': 'PAUSED', 'gasto': 450.0,
         'impressoes': 30000, 'alcance': 9000, 'cliques': 180, 'ctr': 0.6, 'cpc': 2.5, 'frequencia': 3.4, 'leads': 6,
         'cpl': 75.0, 'conversas': 0, 'formularios': 6, 'ult7': None},
    ]
    anuncios = [dict(c, anuncio=f'Anúncio {i + 1}', conjunto='') for i, c in enumerate(camp)]
    semana = {'gasto': 300.0, 'leads': 15, 'cpl': 20.0}
    anterior = {'gasto': 320.0, 'leads': 11, 'cpl': 29.09}
    nomes = ['Fulano de Tal', 'Beltrano Silva', 'Ciclano Souza']
    pessoas = ['Pessoa Um', 'Pessoa Dois', 'Pessoa Tres']
    atrasadas = [{'tipo': rnd.choice(['PROTOCOLAR AÇÃO', 'ANALISAR PROCESSO', 'DAR ANDAMENTO']),
                  'cliente': rnd.choice(nomes), 'processo': '0000000-00.2026.5.12.0000',
                  'data': (hoje - timedelta(days=d)).isoformat(), 'fatal': d % 2 == 0, 'dias': d,
                  'responsaveis': [rnd.choice(pessoas)], 'id': d, 'urgente': d == 3} for d in (3, 9, 15, 40, 95)]
    return {
        'exemplo': True, 'gerado_em': datetime.now().isoformat(timespec='seconds'), 'hoje': hoje.isoformat(),
        'dias': dias,
        'meta': {'diario': diario, 'campanhas': camp, 'anuncios': anuncios,
                 'periodo': {'gasto': 1050.0, 'leads': 36, 'cpl': 29.17}, 'semana': semana,
                 'semana_anterior': anterior, 'ativas': [{'nome': 'CAMPANHA A | QUIZ', 'orcamento_dia': 50}],
                 'analise': coleta.analisar_campanhas(camp, anuncios, semana, anterior)},
        'grape': {'leads_dia': {k: rnd.randint(2, 12) for k in serie},
                  'funil': [{'quadro': 'Funil Comercial', 'coluna': c, 'cards': n} for c, n in
                            (('LIGAR', 120), ('Follow-up 1', 14), ('Fechado - AG para iniciar ação', 5))],
                  'coorte': {'LIGAR': 150, 'Follow-up 1': 20, 'Fechado - AG para iniciar ação': 6},
                  'coorte_fechados': 6, 'conversao_coorte': 6 / 176, 'fechado_aguardando': 5, 'total_tickets': 139},
        'advbox': {'despachadas_dia': {k: rnd.randint(0, 30) for k in serie},
                   'por_pessoa': {p: {'hoje': 3, 'semana': 20, 'periodo': 80} for p in pessoas},
                   'por_tipo': {'PROTOCOLAR AÇÃO': 30, 'PETIÇÃO INTERMEDIÁRIA': 12},
                   'contratos_dia': {k: rnd.choice([0, 0, 1, 2]) for k in serie},
                   'contratos': [{'data': hoje.isoformat(), 'cliente': nomes[0], 'quem': pessoas[0]}],
                   'atrasadas': atrasadas,
                   'atraso_pessoa': {p: {'atrasadas': 2, 'mais_de_30': 1} for p in pessoas},
                   'faixas': {'1-7 dias': 1, '8-30 dias': 2, '31-90 dias': 1, 'mais de 90 dias': 1},
                   'vence_hoje': 2, 'proximos_7': 6, 'comentarios_abertos': 4},
        'djen': {'ultima': hoje.isoformat(), 'dias_sem_varredura': 0, 'publicacoes': 3,
                 'prazos': [{'fatal': (hoje + timedelta(days=4)).isoformat(), 'processo': '0000000-00.2026.5.12.0000',
                             'cliente': nomes[1], 'rotulo': 'Manifestação', 'responsavel': pessoas[1]}]},
    }


def painel():
    exemplo = '--exemplo' in sys.argv
    dias = int(_arg('--dias', 30))
    print(f'Painel de gestão - últimos {dias} dias' + (' (EXEMPLO)' if exemplo else ''))
    dados = dados_exemplo(dias) if exemplo else coleta.coletar(dias)
    os.makedirs(PASTA, exist_ok=True)
    nome = 'painel_gestao_EXEMPLO.html' if exemplo else 'painel_gestao.html'
    destino = os.path.join(PASTA, nome)
    with open(destino, 'w', encoding='utf-8') as fh:
        fh.write(painel_html.montar(dados))
    if not exemplo:
        # foto do dia (numeros e funil) para comparar a evolucao depois
        hist = os.path.join(PASTA, 'historico')
        os.makedirs(hist, exist_ok=True)
        with open(os.path.join(hist, f'{dados["hoje"]}.json'), 'w', encoding='utf-8') as fh:
            json.dump(dados, fh, ensure_ascii=False, indent=1, default=str)
    print(f'   Arquivo: {destino}')
    if '--sem-abrir' not in sys.argv:
        webbrowser.open('file:///' + destino.replace('\\', '/'))
    return destino


def escritorio():
    """Painel do escritorio geral: iniciais, atrasadas, inadimplencia, financeiro, atividade (filtros na pagina)."""
    import escritorio as esc
    import escritorio_html
    meses = int(_arg('--meses', 0)) or None
    destino = os.path.join(PASTA, 'painel_escritorio.html')
    # agendado ao entrar no Windows e as 08h50: so a primeira execucao do dia gera
    if '--uma-vez-por-dia' in sys.argv and os.path.exists(destino) and \
            date.fromtimestamp(os.path.getmtime(destino)) == date.today():
        print('Painel do escritório já gerado hoje: nada a fazer.')
        return destino
    print('Painel do escritório' + (f' - {meses} meses' if meses else ''))
    dados = esc.coletar(meses=meses, refazer='--refazer-cache' in sys.argv)
    os.makedirs(PASTA, exist_ok=True)
    with open(destino, 'w', encoding='utf-8') as fh:
        fh.write(escritorio_html.montar(dados))
    print(f'   {len(dados["protocolos"])} iniciais, {len(dados["atrasadas"])} atrasadas, '
          f'{len(dados["fin"])} lançamentos, {len(dados["atividade"])} baixas, {len(dados["acessos"])} acessos')
    print(f'   Arquivo: {destino}')
    if '--sem-abrir' not in sys.argv:
        webbrowser.open('file:///' + destino.replace('\\', '/'))
    return destino


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    comando = sys.argv[1] if len(sys.argv) > 1 else ''
    if comando == 'painel':
        painel()
    elif comando == 'escritorio':
        escritorio()
    elif comando == 'acessos-login':
        import acessos_advbox
        acessos_advbox.login()
    elif comando == 'acessos':
        import acessos_advbox
        linhas = acessos_advbox.baixar(meses=int(_arg('--meses', 0)) or 12, refazer='--refazer-cache' in sys.argv)
        print(f'{len(linhas)} registros de acesso -> SAIDA/gestao/acessos_advbox.json')
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
