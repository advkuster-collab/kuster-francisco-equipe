"""
Integracao com o Google Agenda - consulta horario livre e cria a reuniao com Google Meet.

Usada pela IA de atendimento do produto imobiliario (IMOBILIARIO/) para marcar a
reuniao na agenda do e-mail do escritorio, com a closer como convidada. O convite NAO vai para o lead: a descricao do evento tem
o resumo interno da pre-qualificacao. O lead recebe o link do Meet pelo WhatsApp.

Credenciais (nunca versionar):
  config/credentials_agenda.json   cliente OAuth "App para computador" do Google Cloud do escritorio
                                   (pode ser o mesmo arquivo do Gmail, copiado com este nome)
  config/token_agenda.json         criado sozinho na 1a autorizacao
Caminhos alternativos: AGENDA_CREDENCIAIS e AGENDA_TOKEN no config/.env.

Primeira vez (abre o navegador; entrar na conta do escritorio, advkusterfrancisco@gmail.com):
  python INTEGRACOES/google_agenda.py autorizar
  python INTEGRACOES/google_agenda.py agendas      (lista as agendas e os IDs)

Escopos: criar/editar eventos e consultar livre/ocupado. Nao le o conteudo de outros eventos.
"""
import os
import sys
import uuid
from datetime import timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCOPES = ['https://www.googleapis.com/auth/calendar.events',
          'https://www.googleapis.com/auth/calendar.freebusy',
          'https://www.googleapis.com/auth/calendar.calendarlist.readonly']
FUSO = timezone(timedelta(hours=-3))   # Brasilia, sem horario de verao desde 2019
FUSO_NOME = 'America/Sao_Paulo'


def _caminho(var, padrao):
    return os.getenv(var) or os.path.join(RAIZ, 'config', padrao)


def arquivo_credenciais():
    return _caminho('AGENDA_CREDENCIAIS', 'credentials_agenda.json')


def arquivo_token():
    return _caminho('AGENDA_TOKEN', 'token_agenda.json')


def configurado():
    """True se ja existe token salvo (o servidor nao pode abrir navegador para login)."""
    return os.path.exists(arquivo_token())


def _credenciais(permitir_login=True):
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials

    creds = None
    if os.path.exists(arquivo_token()):
        creds = Credentials.from_authorized_user_file(arquivo_token(), SCOPES)
    if creds and creds.valid:
        return creds
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())
    else:
        if not permitir_login:
            raise RuntimeError('Google Agenda sem token valido. Rode: python INTEGRACOES/google_agenda.py autorizar')
        if not os.path.exists(arquivo_credenciais()):
            raise RuntimeError(f'Falta {arquivo_credenciais()} (cliente OAuth do Google Cloud do escritorio).')
        from google_auth_oauthlib.flow import InstalledAppFlow
        flow = InstalledAppFlow.from_client_secrets_file(arquivo_credenciais(), SCOPES)
        creds = flow.run_local_server(port=0)
    with open(arquivo_token(), 'w', encoding='utf-8') as f:
        f.write(creds.to_json())
    return creds


def _servico(permitir_login=False):
    from googleapiclient.discovery import build
    return build('calendar', 'v3', credentials=_credenciais(permitir_login), cache_discovery=False)


def _iso(dt):
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=FUSO)
    return dt.isoformat()


def agendas():
    itens = _servico(permitir_login=True).calendarList().list().execute().get('items', [])
    return [(c['id'], c.get('summary', ''), c.get('accessRole', '')) for c in itens]


def conta():
    """E-mail da conta autorizada (o ID da agenda principal e o proprio e-mail)."""
    return _servico().calendarList().get(calendarId='primary').execute().get('id', '')


def ocupados(agenda_id, inicio, fim):
    """Lista de (inicio, fim) ocupados na agenda entre inicio e fim (datetimes)."""
    from datetime import datetime
    corpo = {'timeMin': _iso(inicio), 'timeMax': _iso(fim), 'timeZone': FUSO_NOME,
             'items': [{'id': agenda_id}]}
    r = _servico().freebusy().query(body=corpo).execute()
    cal = (r.get('calendars') or {}).get(agenda_id) or {}
    if cal.get('errors'):
        raise RuntimeError(f'Google Agenda nao deixou consultar {agenda_id}: {cal["errors"]}')
    return [(datetime.fromisoformat(b['start'].replace('Z', '+00:00')).astimezone(FUSO),
             datetime.fromisoformat(b['end'].replace('Z', '+00:00')).astimezone(FUSO))
            for b in cal.get('busy', [])]


def esta_livre(agenda_id, inicio, fim):
    return not ocupados(agenda_id, inicio, fim)


def criar_reuniao(agenda_id, inicio, fim, titulo, descricao='', convidados=None, lembretes_min=(60, 15)):
    """
    Cria o evento com link do Google Meet. `convidados` sao e-mails da EQUIPE
    (recebem o convite e o aviso do Google). Devolve {'id', 'link', 'meet'}.
    """
    evento = {
        'summary': titulo,
        'description': descricao,
        'start': {'dateTime': _iso(inicio), 'timeZone': FUSO_NOME},
        'end': {'dateTime': _iso(fim), 'timeZone': FUSO_NOME},
        'attendees': [{'email': e} for e in (convidados or []) if e and '@' in e],
        'conferenceData': {'createRequest': {'requestId': uuid.uuid4().hex,
                                             'conferenceSolutionKey': {'type': 'hangoutsMeet'}}},
        'reminders': {'useDefault': False,
                      'overrides': [{'method': 'popup', 'minutes': m} for m in lembretes_min]},
    }
    criado = _servico().events().insert(calendarId=agenda_id, body=evento, conferenceDataVersion=1,
                                        sendUpdates='all').execute()
    meet = criado.get('hangoutLink') or ''
    if not meet:
        for p in (criado.get('conferenceData') or {}).get('entryPoints', []):
            if p.get('entryPointType') == 'video':
                meet = p.get('uri', '')
                break
    return {'id': criado.get('id'), 'link': criado.get('htmlLink'), 'meet': meet}


def cancelar(agenda_id, evento_id):
    _servico().events().delete(calendarId=agenda_id, eventId=evento_id, sendUpdates='all').execute()


if __name__ == '__main__':
    sys.path.insert(0, os.path.join(RAIZ, 'NUCLEO'))
    import ambiente  # noqa: F401  (carrega o .env)

    comando = sys.argv[1] if len(sys.argv) > 1 else ''
    if comando == 'autorizar':
        print('Abrindo o navegador para autorizar o Google Agenda...')
        _credenciais(permitir_login=True)
        print('Token salvo em', arquivo_token())
        print('Conta autorizada:', conta())
        comando = 'agendas'
    if comando == 'agendas':
        for i, nome, papel in agendas():
            print(f'{papel:<8} {nome:<40} {i}')
        print('\nUse o ID da agenda em AGENDA_IMOBILIARIO_ID no config/.env ("primary" = agenda principal).')
    else:
        print(__doc__)
        print('Configurado:', configurado())
