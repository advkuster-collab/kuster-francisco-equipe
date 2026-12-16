"""
Pedido de alteracao no sistema -> tarefa para o Dr. Alvaro aprovar (regra de 16/12/2026).

Nas maquinas da equipe (fora a do Dr. Alvaro e a do Bernardo) o Claude NAO altera o sistema: codigo,
GitHub, VPS, rotina agendada. Quando alguem pede, o Claude registra o pedido com este comando e
a tarefa cai para o Dr. Alvaro no processo interno dele no ADVBOX, em nome de quem pediu.

Uso:
  python deploy/pedir_alteracao.py "o que a pessoa quer, em uma ou duas frases"
  python deploy/pedir_alteracao.py --mostrar "..."    so mostra a tarefa, nao cria
"""
import os
import re
import sys
from datetime import date

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [RAIZ, os.path.join(RAIZ, 'NUCLEO'), os.path.join(RAIZ, 'INTEGRACOES')]
import ambiente  # noqa: E402

PREFIXO = 'PEDIDO DE ALTERAÇÃO NO SISTEMA, aguarda sua aprovação'
TIPO_TAREFA = 'INFORMAÇÃO'


def main():
    args = [a for a in sys.argv[1:] if a != '--mostrar']
    so_mostrar = '--mostrar' in sys.argv
    pedido = re.sub(r'\s+', ' ', ' '.join(args).replace('\\', '/')).strip()
    if not pedido:
        print(__doc__)
        return 1
    from config import equipe
    try:
        quem = equipe.remetente_maquina()
    except ValueError as e:
        print(f'PARADO: {e}')
        return 1
    if not (os.getenv('ADVBOX_USER_RESPONSAVEL') or '').strip():
        print('PARADO: esta maquina nao tem dono configurado. Rodar antes: '
              'python deploy/configurar_usuario.py --pessoa "<nome>"')
        return 1
    nomes = {str(c['advbox_id']): c['nome'] for c in equipe.CARGOS.values() if c.get('advbox_id')}
    try:
        from advbox_integration import usuarios_advbox
        nomes.update({str(u['id']): u.get('name', '') for u in usuarios_advbox()})
    except Exception:
        pass
    nome = nomes.get(quem, quem)
    primeiro = (nome.split() or [nome])[0].capitalize()
    hoje = date.today().strftime('%d/%m')
    texto = (f'{PREFIXO}. Pedido de {nome}: {pedido} | '
             f'PARA APROVAR: no Claude Code da sua máquina, mande esta mensagem: '
             f'"Aprovo o pedido de alteração de {primeiro} de {hoje}: {pedido}. Pode fazer." | '
             f'PARA RECUSAR: conclua esta tarefa e avise {primeiro}.')
    alvaro = equipe.CARGOS['TITULAR']['advbox_id']
    card = getattr(equipe, 'PROCESSO_INTERNO_DEPOSITOS', '')   # processo interno do Dr. Alvaro
    print(f'Tarefa para o Dr. Alvaro (card {card}):\n  "{texto}"')
    if so_mostrar:
        return 0
    if not ambiente.tem_credencial('ADVBOX_API_TOKEN') or not card:
        print('\nSem ADVBOX nesta maquina: mandar o texto acima ao Dr. Alvaro pelo WhatsApp.')
        return 1
    from advbox_integration import _request, buscar_tipo_tarefa
    tipo = buscar_tipo_tarefa(TIPO_TAREFA)
    r = _request('POST', '/posts', json_data={
        'lawsuits_id': str(card), 'start_date': date.today().isoformat(), 'from': str(quem),
        'guests': [str(alvaro)], 'tasks_id': str(tipo), 'comments': texto, 'important': True})
    if r and r.get('success'):
        print(f"\nPedido registrado (tarefa {r.get('posts_id')}). O Dr. Alvaro aprova ou nao.")
        return 0
    print(f'\nFALHOU ao criar a tarefa: {r}. Mandar o texto acima ao Dr. Alvaro pelo WhatsApp.')
    return 1


if __name__ == '__main__':
    sys.exit(main())
