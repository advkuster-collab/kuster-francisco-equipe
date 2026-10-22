"""
Horarios da closer: quais oferecer ao lead e como marcar a reuniao.

A IA nunca inventa horario: o codigo calcula os horarios livres (regras de
config/imobiliario.py + livre/ocupado do Google Agenda) e a IA so escolhe um da lista.
Antes de marcar, o horario e conferido de novo na agenda (dois leads no mesmo minuto).

AgendaGoogle  agenda de verdade (precisa do token do Google Agenda)
AgendaFicticia  sem Google: tudo livre e o "evento" so existe na tela (simulacao)
"""
import os
import sys
import threading
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'NUCLEO'))
import ambiente  # noqa: E402,F401

from config.imobiliario import CLOSER, REUNIAO  # noqa: E402
from google_agenda import FUSO  # noqa: E402

DIAS = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']
_trava = threading.Lock()


def _hm(texto):
    h, m = texto.split(':')
    return int(h), int(m)


def descrever(inicio):
    """'terça, 22/10, às 14h30'"""
    hora = f'{inicio.hour}h' + (f'{inicio.minute:02d}' if inicio.minute else '')
    return f'{DIAS[inicio.weekday()]}, {inicio:%d/%m}, às {hora}'


def _candidatos(agora, regras=REUNIAO):
    """Todos os inicios possiveis no horizonte, sem olhar a agenda."""
    dur = timedelta(minutes=regras['duracao_min'])
    passo = dur + timedelta(minutes=regras['intervalo_entre_min'])
    minimo = agora + timedelta(hours=regras['antecedencia_min_horas'])
    dia, uteis = agora.date(), 0
    while uteis < regras['horizonte_dias_uteis']:
        if dia.weekday() in regras['dias_semana']:
            uteis += 1
            for ini, fim in regras['janelas']:
                h, m = _hm(ini)
                t = datetime(dia.year, dia.month, dia.day, h, m, tzinfo=FUSO)
                h, m = _hm(fim)
                limite = datetime(dia.year, dia.month, dia.day, h, m, tzinfo=FUSO)
                while t + dur <= limite:
                    if t >= minimo:
                        yield t, t + dur
                    t += passo
        dia += timedelta(days=1)


def _sobrepoe(a_ini, a_fim, ocupados):
    return any(a_ini < o_fim and o_ini < a_fim for o_ini, o_fim in ocupados)


def opcoes(agenda, agora=None, periodo='QUALQUER', a_partir_de='', excluir=(), quantidade=None):
    """
    Escolhe N horarios livres espalhados (um por meio periodo) para oferecer.
    periodo: QUALQUER, MANHA ou TARDE. a_partir_de: 'AAAA-MM-DD' ou ''.
    """
    agora = agora or datetime.now(FUSO)
    quantidade = quantidade or REUNIAO['opcoes_por_vez']
    todos = list(_candidatos(agora))
    if not todos:
        return []
    ocupados = agenda.ocupados(todos[0][0], todos[-1][1])
    folga = timedelta(minutes=REUNIAO['intervalo_entre_min'])
    livres = []
    for ini, fim in todos:
        if periodo == 'MANHA' and ini.hour >= 12 or periodo == 'TARDE' and ini.hour < 12:
            continue
        if a_partir_de and ini.date().isoformat() < a_partir_de:
            continue
        if ini.isoformat() in excluir or _sobrepoe(ini - folga, fim + folga, ocupados):
            continue
        livres.append(ini)
    escolhidos, meios = [], set()
    for ini in livres:                       # 1a passada: um por meio periodo
        chave = (ini.date(), ini.hour < 12)
        if chave not in meios:
            meios.add(chave)
            escolhidos.append(ini)
        if len(escolhidos) == quantidade:
            break
    for ini in livres:                       # se faltou, completa com o que sobrou
        if len(escolhidos) == quantidade:
            break
        if ini not in escolhidos:
            escolhidos.append(ini)
    return sorted(escolhidos)


def marcar(agenda, inicio, titulo, descricao):
    """Confere de novo e marca. Devolve o evento ({'id','link','meet'}) ou None se ocupou."""
    fim = inicio + timedelta(minutes=REUNIAO['duracao_min'])
    with _trava:
        if agenda.ocupados(inicio, fim):
            return None
        return agenda.criar(inicio, fim, titulo, descricao)


class AgendaGoogle:
    def __init__(self, somente_leitura=False):
        import google_agenda
        self.g = google_agenda
        self.id = os.getenv('AGENDA_IMOBILIARIO_ID') or 'primary'
        self.somente_leitura = somente_leitura

    def ocupados(self, inicio, fim):
        return self.g.ocupados(self.id, inicio, fim)

    def criar(self, inicio, fim, titulo, descricao):
        if self.somente_leitura:
            return {'id': '', 'link': '', 'meet': '(modo sombra: reuniao NAO foi criada)'}
        convidados = [CLOSER['email']] if '@' in CLOSER.get('email', '') else []
        return self.g.criar_reuniao(self.id, inicio, fim, titulo, descricao, convidados)


class AgendaFicticia:
    def __init__(self):
        self.eventos = []

    def ocupados(self, inicio, fim):
        return [(i, f) for i, f, _ in self.eventos if i < fim and inicio < f]

    def criar(self, inicio, fim, titulo, descricao):
        self.eventos.append((inicio, fim, titulo))
        return {'id': f'ficticio-{len(self.eventos)}', 'link': '', 'meet': 'https://meet.google.com/exe-mplo-fic'}
