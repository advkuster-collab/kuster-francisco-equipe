"""
Reativacao de lead da campanha caminhoneiros (COMERCIAL/reativacao.py).

Base: POP GERAL 09/11/2026 item 5.2 e POP 004 FOLLOW-UP v5 (06/11/2026).
Gatilho: o card CAI na coluna "Reativação do lead" do GrapeCRM (a vendedora move).
A gravacao da ligacao ja esta em "Gravações Ligações gerais" (salvamento automatico), sem
nome do cliente. O sistema transcreve as gravacoes recentes e a IA descobre, PELO TEOR DA
TRANSCRICAO, qual delas e a desse cliente. Depois monta a subpasta, o resumo e o plano.
"""

import os

# Pasta da campanha no Google Drive. Windows: Drive para computador (G:). VPS (Linux): o Drive
# montado pelo rclone -> CAMPANHA_CAMINHONEIROS no config/.env
# (ex.: /mnt/gdrive/KF - ESCRITÓRIO/19. DIGITAL/001 - Campanha caminhoneiros).
CAMPANHA = os.getenv('CAMPANHA_CAMINHONEIROS') or \
    r'G:\Meu Drive\KF - ESCRITÓRIO\19. DIGITAL\001 - Campanha caminhoneiros'
_c = lambda *partes: os.path.join(CAMPANHA, *partes)  # noqa: E731

# Onde as gravacoes das ligacoes NAO fechadas caem (POP GERAL 5.1). A gravacao automatica
# do Windows esta salvando em "003 - Gravações Ligações" (a pasta 002 so tem um atalho para
# ela) - por isso as duas. [CONFERIR] com o POP de gravacao, que aponta outro caminho.
PASTAS_GRAVACOES = [
    _c('008 - VENDEDOR', '001- LIGAÇÕES', '002 - Gravações Ligações gerais'),
    _c('008 - VENDEDOR', '001- LIGAÇÕES', '003 - Gravações Ligações'),
]

# Uma subpasta por cliente: NOME COMPLETO (DDD) NUMERO - o padrao que ja existe ali.
PASTA_REATIVACAO = _c('002 - Clientes', '003 - REATIVAÇÃO DE LEAD')

# Banco de follow-ups (004.1): as mensagens do plano saem dele (regra 9 do POP 004).
BANCO_FOLLOWUPS = _c('008 - VENDEDOR', 'BANCO DE MSGS DE FLWP', '01 - BANCO DE FOLLOW-UPS v5 06.11.26.docx')

# Colunas do Funil Comercial no GrapeCRM
COLUNA_REATIVACAO = 'Reativação do lead'
COLUNA_RESPONDEU = 'LIGAR'            # POP 004 regra 1: respondeu -> para tudo -> LIGAR
COLUNA_SEM_RESPOSTA = 'Follow-up 1'   # POP 004: "so entra no FOLLOW-UP 1 se nao responder na data combinada"

# Quem faz a ligacao (para a IA separar as falas na leitura da transcricao)
VENDEDORA = 'Ana Karoline'

# Regra do escritorio: mensagem ao cliente sai para revisao humana. Com True, o plano fica
# AGUARDANDO APROVACAO ate a vendedora rodar `reativacao aprovar` (pode editar o .txt antes).
APROVAR_ANTES_DE_ENVIAR = True

# Gravacoes consideradas para um card: as feitas de DIAS_ANTES_DO_CARD antes de o card cair
# na coluna ate agora. Sem gravacao que bata, tenta de novo por DIAS_PROCURANDO_GRAVACAO
# (a gravacao pode demorar a sincronizar no Drive); depois avisa no painel.
DIAS_ANTES_DO_CARD = 3
DIAS_PROCURANDO_GRAVACAO = 3

# Plano
MAX_MENSAGENS = 4
DIAS_SEM_RESPOSTA_PARA_FOLLOWUP = 2   # depois da ultima mensagem do plano

# POP 004 regra 2: seg a sab, 7h as 21h; melhores horarios 7h, 13h e 19h-20h; domingo e feriado nao.
HORA_INICIO, HORA_FIM = 7, 21
HORARIOS_PREFERIDOS = ['07:00', '13:00', '19:00']
# Feriados nacionais fixos (dd-mm). Moveis (Carnaval, Sexta-feira Santa, Corpus Christi): FERIADOS_EXTRAS no .env
FERIADOS_FIXOS = ['01-01', '21-04', '01-05', '07-09', '12-10', '02-11', '15-11', '20-11', '25-12']

# Prazo de 2 anos (art. 7, XXIX, CF): faltando menos que isto, URGENTE para a Dra. Bruna (POP 002, etapa 2)
DIAS_ALERTA_PRAZO = 90

EXTENSOES_GRAVACAO = ('.mp4', '.m4a', '.mp3', '.ogg', '.wav', '.webm', '.mkv', '.aac', '.opus')
