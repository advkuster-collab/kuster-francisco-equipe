"""
Pre-atendimento do caminhoneiro pela IA (COMERCIAL/pre_atendimento.py).

TERCEIRA EXCECAO a regra de ouro, autorizada pelo Dr. Alvaro em 16/11/2026: a IA faz o primeiro
contato e a qualificacao (ETAPA 2 "Filtrar" do POP 002 - script de ligacao) pelo WhatsApp do
GrapeCRM. Desde 23/11/2026 ela tambem pode FECHAR (secao FECHAMENTO abaixo): honorarios de 30% do
exito com texto fixo, dados, procuracao + CH pelo Autentique. Continua sem negociar, sem prometer
resultado, sem estimar valor e sem dar parecer.

Tudo marcado com 'confirmado': False trava o envio (`pre pendencias`).
"""

# Como a IA se apresenta (decisao do Dr. Alvaro, 16/11/2026: "assistente da Dra. Bruna", sem
# "assistente virtual"). Se o lead perguntar DIRETAMENTE se e robo/automatico, ela nao nega.
ASSISTENTE = 'assistente da Dra. Bruna, do escritório Küster & Francisco'

# Para quem o lead qualificado vai (nome do usuario no GrapeCRM)
VENDEDORA = 'Ana Karoline Silva Garcia'
VENDEDORA_APELIDO = 'Ana Karoline'

# Dr. Alvaro (16/11/2026): mensagem a lead NUNCA cita nome de ninguem da equipe (so "Dra. Bruna").
# Trava no codigo (pre-atendimento, follow-up e reativacao): mensagem com um destes nomes nao sai.
# O nome do proprio lead e ignorado (lead pode se chamar Gabriel, Bernardo...).
NOMES_EQUIPE = ['Ana Karoline', 'Karoline', 'Karol', 'Ana', 'Bernardo', 'Gabriel', 'Fernanda', 'Rita', 'Álvaro', 'Alvaro']

# Etiquetas no card do GrapeCRM (Dr. Alvaro, 16/11/2026). Mostram o estado E servem de controle:
#   IA ATIVA    -> a IA esta conversando com o lead. O sistema poe e tira sozinho.
#                  A equipe poe no card (lead antigo, ou que ela tinha assumido) -> a IA passa a atender.
#   IA PAUSADA  -> a IA parou (a equipe pausou ou escreveu na conversa). O sistema poe sozinho.
#                  A equipe poe -> a IA para. Tira (ou troca por IA ATIVA) -> a IA volta.
# Conversa encerrada pela IA (qualificado, fora do perfil...) fica sem nenhuma das duas.
# As etiquetas precisam existir no Grape (o token da API nao cria etiqueta).
TAG_PAUSAR = 'IA PAUSADA'
TAG_ATENDER = 'IA ATIVA'

# Colunas do Funil Comercial
COLUNA_ENTRADA = 'LIGAR'
# POP 004: sem caso / mais de 2 anos / pediu para parar -> RELACIONAMENTO. Essa coluna ainda NAO
# existe no Grape: enquanto nao existir, o card fica em LIGAR com nota "FORA DO PERFIL".
COLUNA_FORA_DO_PERFIL = 'Relacionamento'
# Dr. Alvaro (16/11/2026): lead que parou de responder no meio do pre-atendimento NAO fica parado:
# o card vai para esta coluna. Desde 11/12/2026 nao ha follow-up automatico: a equipe decide se chama.
COLUNA_SEM_RESPOSTA = 'Follow-up 1'

# Regra do Dr. Alvaro (16/11/2026): lead que e ESCRITORIO DE ADVOCACIA vai para Perdidos e nao recebe
# contato nenhum. Confere nome no WhatsApp, assunto do card e a 1a mensagem. Coluna: a primeira que existir.
COLUNA_PERDIDO = ['Perdidos', 'Perdido', 'Arquivados']

# WhatsApp cadastrado sem o 9: o Grape abre um 2o card para o numero certo. Dr. Alvaro (18/11/2026):
# fica UM card so - o do numero do WhatsApp herda tudo (coluna, assunto, etiquetas, vendedora, notas)
# e o card do formulario vai para esta coluna e e finalizado.
COLUNA_CARD_DUPLICADO = 'Arquivados'
REGEX_ESCRITORIO_ADVOCACIA = r'advog|advocacia|sociedade de advogados|escrit[oó]rio jur[ií]dico|\boab\b'

# Os proprios numeros/contatos do escritorio (ticket interno no Grape): a IA e o follow-up NUNCA falam
# com eles e nao mexem no card. Ultimos 8 digitos de cada numero (config/whatsapp.py).
NUMEROS_DO_ESCRITORIO = ['96049024', '88612281', '35335141']   # Campanha, Operacional, fixo
REGEX_PROPRIO_ESCRITORIO = r'k[uü]ster\s*(e|&)\s*francisco|\bk\s*&\s*f\b'   # so o nome do escritorio (Kuster e sobrenome comum)

# ------------------------------------------------------------------ A IA SO RESPONDE (Dr. Alvaro, 11/12/2026)
# O numero da Campanha foi restringido/suspenso 3 vezes (19/11, 01/12 e 08/12). O WhatsApp pede "so envie
# mensagens para pessoas que entraram em contato com voce primeiro" (faq.whatsapp.com/361005896189245).
# Regra nova:
#   1. A IA responde quem MANDOU mensagem (inclusive o texto pronto do botao do site: "fiz a simulacao",
#      "minha jornada:", "resgatar minha consulta gratuita"), no horario dela (noite e fim de semana).
#   2. A IA NUNCA inicia conversa. Card criado pelo site, nota "Simulacao feita no site" ou card em Aguardando
#      nao disparam nada: o gatilho e so "o lead enviou uma mensagem".
#   3. Quem so preencheu o site fica no card com a nota para a vendedora, que decide e liga/chama a mao.
#   4. Nada de follow-up, segunda mensagem ou lembrete automatico para quem nao respondeu: o follow-up do
#      POP 004 e a reativacao ficam travados no codigo enquanto isto for True.
SO_RESPONDE_QUEM_ESCREVEU = True

# Textos fixos (nao saem da IA). [CONFERIR] com o Dr. Alvaro antes de ligar.
# (a 1a mensagem para quem so preencheu o formulario, 'abertura_formulario', saiu em 11/12/2026: a IA nao abre conversa)
TEXTOS = {
    # quando a qualificacao termina e o lead esta no perfil
    # Dr. Alvaro (16/11/2026): nunca dizer o nome de quem liga; sempre "a gente liga" / "podemos ligar".
    'passou_para_vendedora': (
        'Valeu{saudacao}! Já passei tudo para a equipe da Dra. Bruna. A gente vai te ligar '
        'pra explicar como funciona. Qual o melhor horário pra falar com você?'),
    # lead pediu para falar depois (horario, "amanha", "agora nao posso") e disse quando: a IA para e a
    # vendedora liga no horario combinado. {quando} = horario que o lead deu, com as palavras dele.
    'ligacao_combinada': 'Fechado{saudacao}! A gente te liga {quando}. Boa estrada!',
    # fora do perfil (saida confirmada ha mais de 2 anos / sem caso): RL-00 do banco 004.1, nunca texto da IA.
    # POP 004: nunca dizer que perdeu o direito.
    'fora_do_perfil': (
        'Obrigada por conversar com a gente{saudacao}. Se você tiver algum colega de estrada que saiu da firma nos '
        'últimos 2 anos, passa o meu contato, que a gente confere o caso dele. E se mudar alguma coisa no seu '
        'trabalho, me chama. Boa estrada!'),
    'confirmado': True,     # liberado pelo Dr. Alvaro em 16/11/2026
}

# ------------------------------------------------------------------ FECHAMENTO PELA IA
# Dr. Alvaro (23/11/2026): a IA pode fechar. Depois do filtro ela apresenta os honorarios (30% do exito, so paga
# se receber), pede os dados, confere com o cliente, gera a procuracao + CH (texto do escritorio corrigido:
# COMERCIAL/contrato_caminhoneiro.py) e manda o link do Autentique na conversa, explicando como assinar.
#   - pode fechar: registrado, sem registro, MEI/agregado, justa causa, 24-25 meses da saida, ainda na empresa
#     (24-25 meses e prazo curto saem marcados URGENTE para a Dra. Bruna). Ja tem processo/advogado -> equipe.
#   - sempre avisa que, para fazer o processo, o escritorio liga para pegar todos os detalhes.
#   - nao quer fechar pela IA -> "a gente liga assim que possivel" e o card vai para a vendedora.
#   - pediu desconto -> "vou passar o pedido ao responsavel da equipe e te dou retorno"; a vendedora assume e
#     reporta a Dra. Bruna ou ao Dr. Alvaro. A IA nunca negocia.
#   - assinou -> card em AG DOCS, atribuido a vendedora (ela cobra os documentos, como hoje).
# Os textos abaixo saem do codigo, nunca da IA. Enquanto 'confirmado' for False, a IA NAO fecha: o lead
# qualificado vai para a vendedora como antes.
FECHAMENTO = {
    'confirmado': True,        # aprovado pelo Dr. Alvaro em 30/11/2026
}
HONORARIOS = {
    'percentual': 30,
    'base': 'sobre os valores brutos auferidos em condenação e/ou acordo',
}
# Outorgada (memoria do escritorio: pecas trabalhistas so a Dra. Bruna)
ADVOGADA = {
    'nome': 'Bruna Caroline Busarello',
    'qualificacao': 'brasileira, solteira, advogada regularmente inscrita nos quadros da OAB/SC sob n. 34.761',
}
# Dados que a IA pede para a procuracao (Dr. Alvaro, 24/11/2026: sem nacionalidade e estado civil; tudo numa
# pergunta so). O estado a IA deduz da cidade e o CEP ela completa quando a cidade tem CEP unico; o cliente
# confere os dois na mensagem de conferencia. CEP e opcional: sem ele a procuracao sai sem CEP.
DADOS_PROCURACAO = ['nome_completo', 'cpf', 'logradouro', 'bairro', 'cidade', 'uf']
DADOS_OPCIONAIS = ['cep']
# o que falta, nas palavras do lead (para "So ficou faltando: ...")
NOME_DO_DADO = {
    'nome_completo': 'o nome completo', 'cpf': 'o CPF', 'logradouro': 'a rua com o número', 'bairro': 'o bairro',
    'cidade': 'a cidade', 'uf': 'o estado',
}
PERGUNTA_DADO = {
    'cpf_invalido': 'Acho que algum número do CPF ficou trocado. Pode me mandar de novo, com calma?',
    'faltando': 'Só ficou faltando {itens}. Pode me mandar?',
}
# Duvida se vale a pena / medo de entrar (Dr. Alvaro, 24/11/2026; a IA usa estas ideias, sem prometer resultado)
RESPOSTA_VALE_A_PENA = (
    'É uma dúvida normal{saudacao}. Você não tem nada a perder: não paga nada antes e só paga honorários se '
    'receber. E muitas vezes os motoristas ganham muito dinheiro nesses processos.')
# Conselho a quem ainda trabalha na empresa (texto do Dr. Alvaro, 24/11/2026; a IA usa estas palavras)
CONSELHO_AINDA_NA_EMPRESA = (
    'Só um conselho: não peça a conta nem assine nada antes de falar com a Dra. Bruna. Muitos motoristas já '
    'perderam muito dinheiro por falta de orientação, e não queremos que isso aconteça com você, ok?')
TEXTOS_FECHAMENTO = {
    # depois do filtro, no perfil: honorarios + convite para assinar agora
    # (textos do Dr. Alvaro, 24/11/2026)
    'oferta': (
        'Obrigada pelas respostas{saudacao}! Deixa eu te explicar como funciona no nosso escritório: cobramos 30% '
        'do que você receber no processo, por condenação ou acordo, e apenas se receber. Se não receber nada, não '
        'paga honorários ao escritório. Nada é cobrado antes.'),
    'oferta_2': (
        'Trabalhamos assim porque acreditamos no nosso potencial e porque queremos ajudar os motoristas contra os '
        'patrões que não pagam certo.'),
    'convite': (
        'Se você quiser seguir, eu já preparo a procuração e o contrato para você assinar pelo celular, por um '
        'link. Depois, para fazer o processo, o escritório te liga para pegar todos os detalhes. Vamos seguir?'),
    'pedir_dados': (
        'Ótimo! Vou precisar de alguns dados para preencher a procuração:\n'
        '• Nome completo\n'
        '• CPF\n'
        '• Endereço (rua, número, bairro, cidade e estado)'),
    # {dados} = lista montada pelo codigo
    'conferir': 'Confere se está tudo certo:\n{dados}\n\nPosso gerar o documento?',
    'link': 'Pronto! Aqui está o link para assinar a procuração e o contrato:\n{link}',
    'como_assinar': 'Para assinar é fácil e rápido. Só clicar no link e seguir. Qualquer dúvida pode me perguntar.',
    'assinou': (
        'Recebemos a sua assinatura{saudacao}, obrigada! Agora o escritório vai te ligar para pegar todos os '
        'detalhes do processo e pedir os documentos. Boa estrada!'),
    # nao quer fechar pela IA (prefere falar com alguem)
    'prefere_ligacao': (
        'Sem problema{saudacao}! A gente te liga assim que possível para entender melhor o seu caso e tirar as '
        'suas dúvidas.'),
    'desconto': (
        'Entendi{saudacao}. Vou passar o seu pedido ao responsável da equipe e te dou retorno.'),
}
# Lembretes de assinatura: DESLIGADOS em 11/12/2026 (regra "a IA so responde": nenhum lembrete automatico a quem
# nao respondeu). Sem lembrete, link sem assinatura e sem resposta em HORAS_SEM_RESPOSTA (ou as 8h de dia util)
# vai para a vendedora com a etiqueta ASSINATURA PENDENTE. Os textos antigos, se um dia voltarem:
#   (1, 'Conseguiu abrir o link{saudacao}? Se tiver qualquer dificuldade para assinar, me fala que eu te ajudo.')
#   (12, 'Oi{saudacao}! O link da procuração continua aqui em cima. Leva 1 minutinho para assinar pelo celular. '
#        'Ficou alguma dúvida?')
LEMBRETES_ASSINATURA = []
LEMBRETE_JANELA = ('07:00', '22:30')
# As 8h de dia util, link enviado e nao assinado: a vendedora assume. O card recebe esta etiqueta (criar no
# Grape), nota "ASSINATURA PENDENTE", prioridade urgente e e atribuido a ela. O sistema continua conferindo
# o Autentique: se o cliente assinar depois, o card vai para AG DOCS e a etiqueta sai sozinha.
TAG_ASSINATURA = 'ASSINATURA PENDENTE'
COLUNA_ASSINOU = 'AG DOCS'
# Onde o PDF assinado e salvo (pasta do cliente: NOME (DDD) NUMERO), dentro da campanha no Drive
# (config/reativacao.py CAMPANHA). Se a pasta nao existir, fica so em SAIDA/pre_atendimento/contratos.
PASTA_FECHADOS = ('002 - Clientes', '004 - FECHADO AG AÇÃO INICIAL')
CONSULTA_AUTENTIQUE_MIN = 5         # de quanto em quanto tempo confere se assinou

# Antes de comecar a perguntar, a IA confirma o nome se o do WhatsApp parecer apelido.
# Perguntas de filtro do script (POP 002, etapa 2), nesta ordem:
FILTRO = [
    'ainda esta na empresa ou ja saiu',
    'se saiu: mes e ano da saida; cumpriu aviso ou foi dispensado na hora',
    'como foi a saida: pediu, foi mandado embora, fez acordo ou justa causa',
    'era registrado, sem registro, MEI ou agregado com caminhao proprio',
    'funcao: carreta, truck, rodotrem, tanque, manobrista de patio...',
    'nome da empresa e cidade',
    'se ja entrou com processo contra ela ou falou com outro advogado',
]

# Prazo de 2 anos (script, etapa 2): mais de 24 meses = nao seguir (vai para Relacionamento);
# 24 a 25 meses ou duvida = Dra. Bruna decide; faltando menos de 3 meses = URGENTE.
MESES_LIMITE = 24
MESES_DUVIDA = 25
DIAS_URGENTE = 90

# Tempo esperando o lead parar de digitar antes de responder. Dr. Alvaro (24/11/2026): 1a resposta em ate
# 1 minuto, as seguintes em ate 30 s. O robo roda a cada 10 s e a IA leva ~12 s: 20+10+12 e 10+10+12.
ESPERA_PRIMEIRA_SEGUNDOS = 20
ESPERA_SEGUNDOS = 10
# Horario da IA (Dr. Alvaro, 23/11/2026). Fora dele quem atende e a equipe.
#   - seg a sex: so das 20h00 as 7h59. So entra no pre-atendimento o lead que CHEGOU nesse horario
#     (mandou mensagem no Whatsapp Campanha ou preencheu o formulario); o do formulario recebe a
#     1a mensagem tambem so nesse horario.
#   - sabado, domingo e feriado: o dia todo.
#   - as 8h de um dia util a IA PARA: conversa em andamento vai para a vendedora com o resumo.
# (antes: 17/11/2026, primeiro contato 7h-22h30 todos os dias e resposta a qualquer hora)
NOITE_INICIO, NOITE_FIM = '20:00', '08:00'
FIM_DE_SEMANA_E_FERIADO = True          # sabado, domingo e feriado: IA o dia todo
# Cards que o Dr. Alvaro liberou para a IA atender (e fechar) fora do horario dela (ticket_id do Grape).
# 30/11/2026: Stephanne Tadeu e Altair Lino. Tirar daqui quando o caso terminar.
LIBERADOS_A_QUALQUER_HORA = {
    '853ccd2d-2188-4108-a304-a4689326e708',     # Stephanne Tadeu
    'c050e4b3-a6e9-46e2-9638-653d00d19247',     # Altair Lino
}
# Feriados: os fixos de config/reativacao.py FERIADOS_FIXOS + FERIADOS_EXTRAS no config/.env
# Lead parou de responder no meio da qualificacao: depois disto a IA para e avisa a vendedora
HORAS_SEM_RESPOSTA = 24
# Maximo de mensagens da IA por lead (seguranca contra conversa em loop)
MAX_MENSAGENS_IA = 45      # 25 ate 23/11/2026; o fechamento (honorarios, dados, conferencia, link) soma ~15
