"""
Follow-up automatico da campanha caminhoneiros (COMERCIAL/followup.py).

Estrutura: POP 004 FOLLOW-UP v5 (06/11/2026). Conteudo: 004.1 BANCO DE FOLLOW-UPS v5, copiado
aqui pelo codigo. Se o banco mudar no Drive, atualizar este arquivo (ou pedir ao Claude).

O proprio banco manda: "Aprovar os textos - Dr. Alvaro - antes de usar".
Aprovado e liberado para envio automatico pelo Dr. Alvaro em 16/11/2026.
"""

TEXTOS_CONFIRMADOS = True

# Para quem vai o lead que responde. Dr. Alvaro (16/11/2026): as mensagens NAO citam o nome dela
# ("assistente da Dra. Bruna", "a gente liga"); SEU_NOME so aparece na nota interna do card.
VENDEDORA = 'Ana Karoline Silva Garcia'      # usuario no GrapeCRM
SEU_NOME = 'Ana Karoline'

# Colunas do Funil Comercial. O POP 004 tem etapas que o Grape ainda nao tem: a etapa fica
# controlada no sistema e o card vai para a primeira coluna da lista que existir.
COLUNAS = {
    'LIGAR': ['LIGAR'],
    'FLP1': ['Follow-up 1'],
    'FLP2': ['Follow-up 2'],
    'FLP3': ['follow-up 3'],
    'FLP4': ['Follow-up 4', 'follow-up 3'],
    'ARQ_MENSAL': ['Arquivado mensal', 'Arquivados'],
    'ARQ_PERMANENTE': ['Arquivado permanente', 'Arquivados'],
    'RELACIONAMENTO': ['Relacionamento', 'Arquivados'],
    'RELACIONAMENTO_CICLO': ['Relacionamento', 'Arquivados'],
}

# [HORÁRIO 1] e [HORÁRIO 2] conforme a hora da mensagem (ligacao mais atendida: 13h, 16h, 9h; evitar 12h)
HORARIOS_LIGACAO = {7: ('13h', '16h'), 13: ('16h', '19h'), 19: ('20h', '9h')}

# Valor da simulacao: vem do assunto do ticket ("Fulano — R$ 135.000,00"). [TEMPO] e
# [LINK DA SIMULAÇÃO] ainda nao existem no CRM: a variacao que precisa deles e pulada.
LINK_SIMULACAO = ''

# Regras do POP 004
# Dr. Alvaro (17/11/2026): todos os dias, 7h-22h30, inclusive domingo e feriado
# (antes: regra 2 do POP 004, seg a sab 7h-21h). Formato HH:MM.
HORA_INICIO, HORA_FIM = '07:00', '22:30'
DOMINGO_E_FERIADO = True
# Dr. Alvaro (23/11/2026): follow-up so para quem estiver na coluna de follow-up. O card que ficou 1 dia
# em LIGAR sem responder pode ser movido para Follow-up 1 pelo sistema (confirmado por ele no mesmo dia).
PUXAR_DE_LIGAR = True
PRAZO_ANOS = 2                         # regra 5
MESES_URGENTE = 3

# ------------------------------------------------------------------ fluxo (POP 004, secao 4)
# (dia, hora, codigo). dia = dias a partir do inicio da etapa. Codigo 'LG-..'/'LR-..' = tarefa
# de ligacao para a vendedora (nota interna; a API do Grape nao cria tarefa).
ETAPAS = {
    # FLP 1 - recuperacao imediata: 2 dias, 6 contatos (2 ligacoes + 4 mensagens)
    'FLP1': {'inicio': 'proximo_dia', 'proxima': 'FLP2', 'contatos': [
        (0, '07:00', 'AG-03'), (0, '13:00', 'LG-01'), (0, '19:00', 'AG-04'),
        (1, '07:00', 'AG-02'), (1, '13:00', 'LG-01+EN-04'), (1, '19:00', 'AG-01')]},
    # FLP 2 - semana seguinte, seg a qui, encadeados (dor -> pergunta -> caso parecido -> audio)
    'FLP2': {'inicio': 'proxima_segunda', 'proxima': 'FLP3', 'contatos': [
        (0, '07:00', 'GT-01'), (1, '07:00', 'GT-02'), (2, '13:00', 'PS-01'), (3, '13:00', 'AM-01')]},
    # FLP 3 - 1a semana do mes seguinte: seg, qua, sex
    'FLP3': {'inicio': 'primeira_segunda_mes_seguinte', 'proxima': 'FLP4', 'contatos': [
        (0, '13:00', 'LR-01+AG-08'), (2, '13:00', 'IN-01'), (4, '13:00', 'EN-04')]},
    # FLP 4 - quinzenal, 2 meses, 4 contatos (comeca 15 dias depois do FLP 3)
    'FLP4': {'inicio': 'mais_15_dias', 'proxima': 'ARQ_MENSAL', 'contatos': [
        (0, '13:00', 'CD-02'), (14, '13:00', 'PS-04'), (29, '13:00', 'PS-06'), (44, '13:00', 'DP-01')]},
    # Arquivado mensal - 12 meses, 1 por mes (comeca 30 dias depois do FLP 4)
    'ARQ_MENSAL': {'inicio': 'mais_30_dias', 'proxima': 'ARQ_PERMANENTE', 'contatos': [
        (30 * i, '13:00', c) for i, c in enumerate(
            ['AG-08', 'TX-07', 'LG-02', 'PS-02', 'EN-02', 'VD-01', 'IN-02', 'AE-03', 'PS-07', 'PS-03', 'AM-02', 'TX-08'])]},
    # Arquivado permanente - 1 a cada 60 dias, para sempre (rodizio de 12, depois proxima variacao)
    'ARQ_PERMANENTE': {'inicio': 'mais_60_dias', 'proxima': 'ARQ_PERMANENTE', 'contatos': [
        (60 * i, '13:00', c) for i, c in enumerate(
            ['AG-01', 'AG-02', 'AE-04', 'EN-02', 'IN-03', 'PS-02', 'PS-05', 'DP-02', 'LG-02', 'PG-03', 'AU-03', 'TX-08'])]},
    # Relacionamento - sem caso / pediu para parar / prazo vencido: indicacao + 1 contato a cada 6 meses
    'RELACIONAMENTO': {'inicio': 'hoje', 'proxima': 'RELACIONAMENTO_CICLO', 'contatos': [
        (0, '13:00', 'RL-00'), (182, '13:00', 'RL-01'), (365, '13:00', 'RL-02'), (547, '13:00', 'RL-03'),
        (730, '13:00', 'RL-04')]},
    # depois dos 24 meses: "recomeça no RL-01, com a proxima variacao" (sem repetir o RL-00)
    'RELACIONAMENTO_CICLO': {'inicio': 'mais_182_dias', 'proxima': 'RELACIONAMENTO_CICLO', 'contatos': [
        (0, '13:00', 'RL-01'), (182, '13:00', 'RL-02'), (365, '13:00', 'RL-03'), (547, '13:00', 'RL-04')]},
}

# Datas especiais (fora do ciclo, sem venda): para quem esta no FLP 4, Arquivados ou Relacionamento
DATAS_ESPECIAIS = {'25-07': 'DT-01', '16-09': 'DT-02', '24-12': 'DT-03'}
ETAPAS_DATAS_ESPECIAIS = ('FLP4', 'ARQ_MENSAL', 'ARQ_PERMANENTE', 'RELACIONAMENTO', 'RELACIONAMENTO_CICLO')

# Pecas que dependem de midia (audio, imagem, video, PDF) ou de condicao que a automacao nao confere.
# Enquanto nao houver link publico/condicao, sai o texto reserva (regra do banco: "sem o dado,
# usar a outra variacao"). Para ligar uma midia: colocar o link publico em MIDIAS.
MIDIAS = {}   # ex.: 'AM-01': 'https://.../AM-01.ogg'
RESERVAS = {
    'AM-01': 'PG-01', 'AM-02': 'PG-03', 'VD-01': 'AG-08', 'AE-03': 'TX-09', 'AE-04': 'TX-09',
    'PS-04': 'TX-10', 'PS-05': 'PS-01', 'PS-06': 'PG-03', 'PS-03': 'PS-01', 'AU-03': 'TX-03',
    'TX-08': 'TX-09', 'RL-04': 'RL-01',
}

# ------------------------------------------------------------------ textos (004.1 v5, copiados)
# Variaveis: [NOME] [SEU NOME] [VALOR] [TEMPO] [HORÁRIO 1] [HORÁRIO 2] [LINK DA SIMULAÇÃO]
TEXTOS = {
    'AG-01': {'A': '[NOME], aqui é a assistente da Dra. Bruna. Você ainda quer receber o que a firma te deve?',
              'B': '[NOME], sim ou não: o senhor ainda quer correr atrás das horas extras que a empresa não pagou?',
              'C': '[NOME], vai deixar esse dinheiro com a empresa ou vamos buscar?'},
    'AG-02': {'A': '[NOME], uma coisa importante sobre a sua simulação de horas extras: a cobrança só pega os últimos 5 anos. '
                   'Cada mês que passa, um mês de hora extra sai da conta. Quem espera, perde. Qual o melhor horário pra gente te ligar?',
              'B': '[NOME], cada mês que o seu caso fica parado é um mês de hora extra que sai da conta, e não volta mais. Vamos travar isso hoje?',
              'C': '[NOME], a empresa agradece cada mês que o senhor espera. Bora conferir o seu caso essa semana?'},
    'AG-03': {'A': '[NOME], aqui é a assistente da Dra. Bruna, sobre a sua simulação de horas extras. '
                   'Posso te mandar um áudio rapidinho explicando o que dá pra fazer no seu caso?',
              'B': '[NOME], posso te mandar um áudio de 30 segundos? É sobre a sua simulação de horas extras.'},
    'AG-04': {'A': '[NOME], aqui é a assistente da Dra. Bruna. Separei um horário pra falar da sua simulação de horas extras. '
                   'A gente liga hoje às 19h ou amanhã às 7h30?',
              'B': '[NOME], deixei um horário reservado pra você amanhã cedo. 7h30 ou 13h?'},
    'AG-08': {'A': '[NOME], aqui é a assistente da Dra. Bruna. O senhor ainda é motorista?',
              'B': '[NOME], tudo bem? Ainda tá rodando de caminhão?',
              'C': '[NOME], uma pergunta só: o senhor continua na estrada?'},
    'TX-01': {'A': '[NOME], sua simulação apontou R$ [VALOR]. Pode estar alta? Pode. Pode existir valor de verdade aí? Também pode. '
                   'O que não faz sentido é o senhor ter trabalhado [TEMPO] e deixar isso parado sem nem descobrir. Tempo de estrada não '
                   'volta, e prazo também não. Podemos te ligar 15 minutos hoje, às [HORÁRIO 1] ou às [HORÁRIO 2]?',
              'B': '[NOME], R$ [VALOR] foi o que deu na sua simulação. É uma estimativa, mas é dinheiro do seu trabalho. Vale 15 minutos '
                   'para conferir? A gente liga às [HORÁRIO 1] ou às [HORÁRIO 2].',
              'C': '[NOME], o senhor fez a conta e deu R$ [VALOR]. Agora falta o principal: saber se isso se confirma no seu caso. '
                   'Podemos te ligar 15 minutos hoje?'},
    'TX-02': {'A': '[NOME], quantos domingos o senhor já perdeu na estrada? Foram [TEMPO] nessa rotina e a sua simulação chegou a '
                   'R$ [VALOR]. O tempo não volta. Se parte desse trabalho ficou sem pagar, o dinheiro também pode ficar para trás. '
                   'A gente liga às [HORÁRIO 1] ou às [HORÁRIO 2]?',
              'B': '[NOME], aniversário, Natal, domingo com a família... quanto disso ficou na estrada? Se o trabalho não foi pago '
                   'direito, dá para conferir em 15 minutos.',
              'C': '[NOME], foram [TEMPO] de rotina pesada. O senhor merece pelo menos saber se foi pago certo. Qual horário fica bom?'},
    'TX-03': {'A': '[NOME], o senhor já saiu da empresa, e agora o relógio está correndo. Para cobrar direitos trabalhistas existe '
                   'prazo. Deixar para depois pode significar deixar parte desse dinheiro para trás. Podemos te ligar 15 minutos para '
                   'explicar onde o senhor está nesse prazo?',
              'B': '[NOME], depois que sai da empresa o prazo começa a correr. Quanto antes conferir, mais fácil achar documento e '
                   'colega que confirme. 15 minutos hoje?',
              'C': '[NOME], uma coisa que pouca gente sabe: o prazo para cobrar começa a contar no dia em que o senhor saiu. Vamos '
                   'conferir o seu enquanto dá tempo?'},
    'TX-03-TRABALHA': {
              'A': '[NOME], enquanto o senhor ainda está na empresa, a sua história continua sendo escrita: jornada, noites, espera e '
                   'horas a mais continuam se acumulando. O melhor momento para entender o seu caso é antes de perder informação e '
                   'documento. A gente liga às [HORÁRIO 1] ou às [HORÁRIO 2]?',
              'B': '[NOME], conferir o seu caso agora não avisa a empresa de nada: fica só entre o senhor e a nossa equipe. Posso te '
                   'ligar 15 minutos?',
              'C': '[NOME], muita gente espera sair da empresa para conferir e perde informação no caminho. Dá para olhar agora, com '
                   'discrição. Qual horário fica bom?'},
    'TX-07': {'A': '[NOME], muita gente só confere os direitos depois que sai da empresa, e aí descobre que o prazo já estava '
                   'correndo. Se o senhor saiu nos últimos meses, vale conferir agora.',
              'B': '[NOME], trocou de transportadora neste ano? Se sim, o prazo do contrato antigo já está correndo.',
              'C': '[NOME], se o senhor foi mandado embora ou pediu as contas recentemente, este é o melhor momento para conferir.'},
    'TX-08': {'A': '[NOME], já faz um bom tempo da sua simulação. Muita coisa muda: empresa, rotina, salário. Quer refazer a conta? '
                   'É rapidinho: [LINK DA SIMULAÇÃO]',
              'B': '[NOME], quer saber quanto daria hoje a sua conta de horas extras? Refaz a simulação em 2 minutos: [LINK DA SIMULAÇÃO]',
              'C': '[NOME], a calculadora continua aberta para o senhor e para os colegas: [LINK DA SIMULAÇÃO]'},
    'TX-09': {'A': 'Oi, [NOME]! Faz um tempo que não nos falamos. O senhor ainda está rodando?',
              'B': '[NOME], tudo certo na estrada? Continua de carreta?',
              'C': '[NOME], ainda está no transporte ou mudou de ramo?'},
    'TX-10': {'A': '[NOME], tempo esperando para carregar e descarregar também é tempo de trabalho. Muita gente nunca conferiu isso. '
                   'Quer que a Dra. Bruna olhe o seu caso?',
              'B': '[NOME], quem roda de madrugada, entre 22h e 5h, tem regra própria de pagamento. O senhor rodava nesse horário?',
              'C': '[NOME], o senhor conseguia parar pelo menos 1 hora para almoçar todo dia? Se não, isso também entra na conta.'},
    'PG-01': {'A': 'Seu [NOME]?', 'B': '[NOME], tudo certo?', 'C': 'Oi, [NOME]! Conseguiu ver minha mensagem?'},
    'PG-03': {'A': '[NOME], ainda é este o seu número?', 'B': 'Seu [NOME], tudo bem por aí?', 'C': '[NOME], sumiu! Tudo bem?'},
    'EN-02': {'A': '[NOME], me ajuda a atualizar o seu atendimento? Responde com um número:\n1 - Ainda trabalho na mesma empresa\n'
                   '2 - Saí há menos de 2 anos\n3 - Saí há mais de 2 anos\n4 - Mudei de empresa'},
    'EN-04': {'A': '[NOME], aqui é a assistente da Dra. Bruna, sobre a sua simulação de horas extras. Me responde só com '
                   'o número:\n1 - Me liga hoje\n2 - Me liga outro dia\n3 - Não tenho mais interesse'},
    # GT-01 / GT-02: o mesmo tema (A espera, B domingo, C madrugada) na segunda e na terca
    'GT-01': {'A': '[NOME], a sua simulação deu R$ [VALOR]. E ela nem conta o tempo que o senhor ficou parado esperando carregar e '
                   'descarregar. Esse tempo também é trabalho, e quase ninguém cobra.',
              'B': '[NOME], R$ [VALOR] foi a conta da sua jornada de semana. Quantos domingos e feriados o senhor rodou nesses [TEMPO]? '
                   'A empresa não te pagou em dobro por eles, pagou?',
              'C': '[NOME], quem roda depois das 22h tem adicional noturno. A sua simulação deu R$ [VALOR], e a madrugada pode deixar '
                   'essa conta maior.'},
    'GT-02': {'A': '[NOME], ontem falei da espera de carga. Me responde só sim ou não: o senhor ficava mais de 2 horas esperando para '
                   'carregar ou descarregar?',
              'B': '[NOME], sim ou não: o senhor rodava domingo e feriado?',
              'C': '[NOME], sim ou não: o senhor rodava de madrugada, entre 22h e 5h?'},
    'PS-01': {'A': '[NOME], olha isso 👇 O Supremo decidiu: aquele tempo parado na fila esperando carregar ou descarregar conta como '
                   'trabalho e entra na hora extra. Muita empresa ainda não paga. '
                   'https://agenciabrasil.ebc.com.br/justica/noticia/2023-07/stf-derruba-11-pontos-da-lei-dos-caminhoneiros — O senhor '
                   'ficava muito tempo parado em pátio? Podemos te ligar 5 minutos hoje?',
              'B': '[NOME], olha isso 👇 O TST já está mandando transportadora pagar o tempo de espera de carga e descarga. Decisão '
                   'unânime. https://www.tst.jus.br/-/caminhoneiro-deve-receber-por-tempo-de-espera-com-carga-e-descarga — Quanto tempo '
                   'o senhor ficava parado no cliente? Podemos te ligar hoje?',
              'C': '[NOME], olha isso 👇 A empresa diz que "não tem como controlar seu horário"? A Justiça já decidiu: se o caminhão '
                   'tem rastreador, tem controle sim, e a hora extra é devida. '
                   'https://conjur.com.br/2018-mar-26/rastreamento-satelite-controlar-jornada-caminhoneiro/ — Seu caminhão tinha '
                   'rastreador? Podemos te ligar 5 minutos hoje?'},
    'PS-02': {'A': '[NOME], olha isso 👇 Saiu agora em agosto: caminhoneiro que fazia 16 horas por dia e só folgava 2 dias a cada 20 vai '
                   'receber cerca de R$ 80 mil. https://www.trt4.jus.br/portais/trt4/modulos/noticias/51064831 — A sua rotina parece '
                   'com essa? Podemos te ligar hoje pra Dra. Bruna te explicar?',
              'B': '[NOME], olha isso 👇 A Marfrig foi condenada pelo TST a pagar R$ 1,7 milhão por jornada muito acima do limite, mesmo '
                   'dizendo que não dava pra controlar (tinha GPS). https://www.tst.jus.br/-/frigor%C3%ADfico-vai-pagar-r-1-7-milh%C3%A3o-'
                   'por-impor-jornada-excessiva-a-motoristas — Se nem empresa grande escapa, vale olhar o seu. Podemos te ligar hoje?'},
    'PS-07': {'A': '[NOME], a Dra. Bruna abriu poucos horários essa semana para analisar casos de motorista, sem custo. Ainda tem às '
                   '[HORÁRIO 1] e às [HORÁRIO 2]. Quer garantir o seu? Responde QUERO.'},
    'IN-01': {'A': '[NOME], como o senhor não nos respondeu, imagino que já tenha resolvido a sua situação. Mas certamente conhece '
                   'algum colega caminhoneiro com jornada pesada, noites na estrada, pouco descanso ou horas que não são pagas direito. '
                   'Se lembrar de alguém, encaminhe o nosso contato ou, se ele autorizar, me passe o número que a gente fala direto com ele.'},
    'IN-02': {'A': '[NOME], quem mais rodava com o senhor nessa empresa? Às vezes o colega está na mesma situação e nem sabe. Pode '
                   'passar o nosso contato.'},
    'IN-03': {'A': '[NOME], se algum colega caminhoneiro tiver dúvida sobre hora extra ou espera de carga, pode passar o nosso contato. '
                   'A gente atende o Brasil inteiro, tudo pelo celular.'},
    'CD-02': {'A': '[NOME], aqui é a assistente da Dra. Bruna. Me tira uma dúvida rápida: o senhor ainda tá na firma ou já saiu?'},
    'DP-01': {'A': '[NOME], como não conseguimos conversar, vou encerrar o seu atendimento por aqui. Se ainda quiser conferir o seu '
                   'caso, é só me responder até sexta que eu mantenho aberto.'},
    'DP-02': {'A': '[NOME], vou fazer uma limpeza nos atendimentos parados. Quer que eu mantenha o seu aberto? Responde SIM ou NÃO.'},
    'RL-00': {'A': '[NOME], obrigada por conversar com a gente. Se o senhor tiver algum colega que saiu da firma nos últimos 2 anos, '
                   'passa o meu contato, que a gente confere o caso dele. E se mudar alguma coisa no seu trabalho, me chama.'},
    'RL-01': {'A': 'Oi, [NOME], tudo certo na estrada? Passando para saber como está a relação com a empresa hoje. Se pintar qualquer '
                   'dúvida sobre jornada, acerto ou demissão, pode me chamar aqui.',
              'B': '[NOME], tudo bem? Aliás: o senhor trabalhou em outra transportadora nos últimos 2 anos? Esse contrato também pode '
                   'ter hora extra para receber.'},
    'RL-02': {'A': '[NOME], quem rodava com o senhor e saiu da firma recentemente? Às vezes o colega tem dinheiro para receber e nem '
                   'sabe. Pode passar o nosso contato.'},
    'RL-03': {'A': '[NOME], mudou de transportadora? Se saiu de alguma nos últimos 2 anos, o prazo desse contrato já está correndo. '
                   'Vale conferir enquanto dá tempo.'},
    'DT-01': {'A': '[NOME], hoje é o Dia do Motorista. Quem leva o Brasil nas costas merece respeito todos os dias. Feliz dia e boa '
                   'estrada! Equipe da Dra. Bruna.'},
    'DT-02': {'A': '[NOME], feliz Dia do Caminhoneiro! Obrigado por cada quilômetro rodado. Equipe da Dra. Bruna.'},
    'DT-03': {'A': '[NOME], que o senhor esteja em casa com a família neste Natal. Boas festas! Equipe da Dra. Bruna.'},
}

# Ligacoes: viram nota interna para a vendedora (o roteiro esta no banco, secoes 7 e 8)
LIGACOES = {
    'LG-01': 'Ligação de follow-up (roteiro LG-01 do banco). Não atendeu: o sistema manda o TX-03 em seguida.',
    'LG-02': 'Ligação de retomada (roteiro LG-02 do banco): "o senhor ainda está na mesma empresa?". Se saiu, pedir mês e ano.',
    'LR-01': 'Chamada rápida: tocar 2 ou 3 vezes e desligar (fica a chamada perdida). O sistema manda o texto do dia em seguida.',
}
