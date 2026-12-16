"""
Diz ao sistema QUEM USA ESTE COMPUTADOR (pedido do Dr. Alvaro, 16/12/2026).

Comando dado na maquina de um advogado tem que sair no nome dele, nao no do Dr. Alvaro.
Este script grava, so nesta maquina (nada vai para o GitHub):
  - config/.env  ADVBOX_USER_RESPONSAVEL = ID do ADVBOX da pessoa  (remetente das tarefas)
  - git config user.name / user.email deste repositorio            (autor das versoes salvas)
A conta do Claude Code e a do Dr. Alvaro em todas as maquinas, de proposito: nao muda aqui.

Uso (uma vez em cada computador; o Claude da maquina faz sozinho, ver CLAUDE.md):
  python deploy/configurar_usuario.py                      pergunta quem e e grava
  python deploy/configurar_usuario.py --pessoa "Bruna"     grava sem perguntar (nome ou ID do ADVBOX)
  python deploy/configurar_usuario.py --checar             so mostra como esta, nao muda nada
"""
import os
import re
import subprocess
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
sys.path.insert(0, os.path.join(RAIZ, 'NUCLEO'))
sys.path.insert(0, os.path.join(RAIZ, 'INTEGRACOES'))
ENV = os.path.join(RAIZ, 'config', '.env')
EMAIL_PADRAO = 'advkusterfrancisco@gmail.com'
SO_ADVBOX = False


def _git(*args):
    r = subprocess.run(['git', '-C', RAIZ, *args], capture_output=True, text=True, encoding='utf-8')
    return (r.stdout or '').strip()


def _env_atual():
    try:
        with open(ENV, encoding='utf-8') as f:
            for linha in f:
                m = re.match(r'\s*ADVBOX_USER_RESPONSAVEL\s*=\s*(.*)', linha)
                if m:
                    return m.group(1).strip().strip('"\'')
    except FileNotFoundError:
        pass
    return ''


def _gravar_env(valor):
    linhas = []
    if os.path.exists(ENV):
        with open(ENV, encoding='utf-8') as f:
            linhas = f.read().splitlines()
    nova = f'ADVBOX_USER_RESPONSAVEL={valor}'
    for i, l in enumerate(linhas):
        if re.match(r'\s*#?\s*ADVBOX_USER_RESPONSAVEL\s*=', l):
            linhas[i] = nova
            break
    else:
        linhas += ['', '# Quem usa este computador (deploy/configurar_usuario.py)', nova]
    with open(ENV, 'w', encoding='utf-8') as f:
        f.write('\n'.join(linhas) + '\n')


def _pessoas():
    """[(id, nome)] do ADVBOX; sem token, so as de config/equipe.py."""
    from config.equipe import CARGOS
    pessoas = {str(c['advbox_id']): c['nome'] for c in CARGOS.values() if c.get('advbox_id')}
    try:
        import ambiente
        if ambiente.tem_credencial('ADVBOX_API_TOKEN'):
            from advbox_integration import usuarios_advbox
            for u in usuarios_advbox():
                pessoas.setdefault(str(u.get('id')), u.get('name', ''))
    except Exception:
        pass
    return sorted(pessoas.items(), key=lambda x: x[1].upper())


def mostrar():
    valor = _env_atual()
    nome = ''
    if valor:
        nome = dict(_pessoas()).get(valor, '') if valor.isdigit() else valor
    print('Este computador:')
    print(f"  ADVBOX (remetente das tarefas): {valor or 'NAO CONFIGURADO -> sai como Dr. Alvaro'}"
          + (f' = {nome}' if nome and nome != valor else ''))
    print(f"  Git (autor das versoes):        {_git('config', 'user.name') or 'nao configurado'}"
          f" <{_git('config', 'user.email')}>")
    print('  Claude Code: conta do Dr. Alvaro em todas as maquinas, de proposito (a equipe trabalha como')
    print('  extensao dele). Quem esta digitando e o dono gravado acima, nao a conta.')


def configurar(pessoa=None, email=None):
    mostrar()
    pessoas = _pessoas()
    if pessoa is None:
        print('\nQuem usa este computador?')
        for i, (uid, nome) in enumerate(pessoas, 1):
            print(f'  {i:2}. {nome}  (ADVBOX {uid})')
        resp = input('Numero da lista (ou nome; Enter cancela): ').strip()
    else:
        resp = pessoa.strip()
    if not resp:
        print('Nada alterado.')
        return 1
    if pessoa is None and resp.isdigit() and 1 <= int(resp) <= len(pessoas):
        uid, nome = pessoas[int(resp) - 1]
    elif resp.isdigit() and resp in dict(pessoas):
        uid, nome = resp, dict(pessoas)[resp]
    else:
        import unicodedata

        def _n(s):
            return ''.join(c for c in unicodedata.normalize('NFD', s.upper()) if not unicodedata.combining(c))
        achados = [(u, n) for u, n in pessoas if _n(resp) in _n(n)]
        if len(achados) != 1:
            # nome completo digitado diferente do ADVBOX (sobrenome a mais/a menos): conta as palavras
            # do nome digitado que batem com o inicio de alguma palavra do nome no ADVBOX
            palavras = [w for w in _n(resp).split() if len(w) > 2 and w not in ('DOS', 'DAS')]
            pontos = {}
            for u, n in pessoas:
                partes = _n(n).split()
                pontos[(u, n)] = sum(any(p.startswith(w) or w.startswith(p) for p in partes if len(p) > 2)
                                     for w in palavras)
            melhor = max(pontos.values() or [0])
            topo = [k for k, v in pontos.items() if v == melhor]
            if melhor >= 2 and len({u for u, _ in topo}) == 1:
                achados = topo[:1]
        if len(achados) != 1:
            print('Nao achei uma pessoa so com esse nome' + (': ' + ', '.join(n for _, n in achados) if achados else
                  ' no ADVBOX') + '. Nada alterado.')
            return 1
        uid, nome = achados[0]
    if email is None:
        email = (input(f'E-mail para o Git (Enter = {EMAIL_PADRAO}): ').strip() if pessoa is None else '') or EMAIL_PADRAO

    _gravar_env(uid)
    _git('config', 'core.hooksPath', 'deploy/hooks')   # trava de envio: so Dr. Alvaro e Bernardo
    if not SO_ADVBOX:
        _git('config', 'user.name', nome)
        _git('config', 'user.email', email)
    print(f'\nOK. Comandos dados neste computador saem em nome de {nome}.')
    return 0


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(description='Quem usa este computador')
    ap.add_argument('--checar', action='store_true', help='so mostra, nao muda nada')
    ap.add_argument('--pessoa', help='nome ou ID do ADVBOX (grava sem perguntar)')
    ap.add_argument('--email', help='e-mail do autor no Git (padrao: o do escritorio)')
    ap.add_argument('--so-advbox', action='store_true', help='grava so o .env, sem mexer no Git')
    a = ap.parse_args()
    if a.checar:
        sys.exit(mostrar())
    SO_ADVBOX = a.so_advbox
    sys.exit(configurar(a.pessoa, a.email))
