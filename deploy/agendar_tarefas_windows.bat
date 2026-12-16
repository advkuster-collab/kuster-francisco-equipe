@echo off
REM =============================================================================
REM  Agenda TODAS as rotinas automaticas no Agendador de Tarefas do Windows,
REM  na pasta "Küster" do Agendador. Logs em logs\ (um arquivo por rotina).
REM
REM    deploy\agendar_tarefas_windows.bat            cria ou atualiza (pode rodar de novo)
REM    deploy\agendar_tarefas_windows.bat /listar    mostra o que esta agendado
REM    deploy\agendar_tarefas_windows.bat /remover   apaga todas as rotinas "Küster"
REM    acrescente /sem-pausa para nao esperar uma tecla no final
REM
REM  IMPORTANTE:
REM  - Rodar na maquina que fica LIGADA no escritorio, com o usuario que usa o sistema.
REM  - As rotinas rodam com o usuario conectado. Para rodar com a sessao bloqueada/
REM    deslogada: Agendador > pasta Küster > tarefa > Propriedades > "Executar
REM    estando o usuario conectado ou nao".
REM  - Se as rotinas forem para a VPS (docs\DEPLOY_VPS.md), rode /remover aqui:
REM    as duas maquinas juntas mandariam mensagem em dobro para o cliente.
REM  - Modulo que ainda nao existe na maquina e pulado sem erro (rodar_rotina.bat).
REM =============================================================================
setlocal EnableExtensions
cd /d "%~dp0.."
set "PASTA=%cd%"
set "MODO=criar"
set "SEMPAUSA="
if /I "%~1"=="/sem-pausa" set "SEMPAUSA=1"
if /I "%~2"=="/sem-pausa" set "SEMPAUSA=1"
if /I "%~1"=="/remover" set "MODO=remover"
if /I "%~1"=="/listar" (
  schtasks /Query /FO CSV /NH | findstr /I /C:"Küster"
  goto fim
)
if not exist "%PASTA%\logs" mkdir "%PASTA%\logs"
set ERROS=0

if "%MODO%"=="criar" (
  echo Agendando as rotinas em "%PASTA%" ...
  REM remove as tarefas antigas do agendar_acompanhamento_windows.bat, agora na pasta Küster
  for %%H in (09 13 17) do schtasks /Delete /F /TN "Küster Contratacao %%H" >nul 2>&1
) else (
  echo Removendo as rotinas da pasta Küster do Agendador...
)

REM            NOME NO AGENDADOR                          FREQ     DIAS                  HORA   LOG                              COMANDO
call :tarefa "Contratacao - acompanhar 09h"               DAILY    ""                    09:00  contratacao_acompanhar           "CONTRATACAO\main.py acompanhar --enviar"
call :tarefa "Contratacao - acompanhar 13h"               DAILY    ""                    13:00  contratacao_acompanhar           "CONTRATACAO\main.py acompanhar --enviar"
call :tarefa "Contratacao - acompanhar 17h"               DAILY    ""                    17:00  contratacao_acompanhar           "CONTRATACAO\main.py acompanhar --enviar"
REM seg a sex, de 15 em 15 min das 08h as 19h: documento assinado no Autentique vira tarefa para o Dr. Alvaro
call :tarefa "Contratacao - assinaturas Autentique"       WEEKLY   "MON,TUE,WED,THU,FRI" 08:00  contratacao_assinaturas          "CONTRATACAO\main.py assinaturas --criar-tarefas" "/RI 15 /DU 11:00"
REM A varredura do DJEN roda na VPS desde 16/11/2026 (systemd 07:30, deploy\vps_controladoria_diaria.sh).
REM O painel de gestao baixa o resumo de la (VPS_SSH no config\.env). Nao agendar aqui tambem.
REM call :tarefa "Controladoria - varredura"                  DAILY    ""                    07:30  controladoria_varredura          "CONTROLADORIA\main.py varredura --dias 3"
REM painel de gestao (so leitura): atualiza SAIDA\gestao\painel_gestao.html depois da varredura e no fim do dia
call :tarefa "Gestao - painel 07h45"                      DAILY    ""                    07:45  gestao_painel                    "GESTAO\main.py painel --sem-abrir"
call :tarefa "Gestao - painel 18h"                        DAILY    ""                    18:00  gestao_painel                    "GESTAO\main.py painel --sem-abrir"
REM painel do escritorio (so leitura): primeira coisa do dia - ao entrar no Windows (5 min depois) e,
REM se o computador ja estava ligado, as 07h40. Gera uma vez por dia (--uma-vez-por-dia).
call :tarefa "Gestao - escritorio 08h50"                  DAILY    ""                    08:50  gestao_escritorio                "GESTAO\main.py escritorio --sem-abrir --uma-vez-por-dia"
REM "ao entrar": pasta Inicializar do usuario (ONLOGON no Agendador exige administrador)
set "INICIO=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
if "%MODO%"=="remover" (
  del /Q "%INICIO%\kf_painel_escritorio.vbs" >nul 2>&1 && echo   removida  Gestao - escritorio ao entrar
) else (
  copy /Y "%PASTA%\deploy\ao_entrar_windows.vbs" "%INICIO%\kf_painel_escritorio.vbs" >nul && echo   OK        Gestao - escritorio ao entrar  [Inicializar]
)
call :tarefa "Comercial - conferencia da manha"             WEEKLY   "MON,TUE,WED,THU,FRI" 08:00  comercial_painel                 "COMERCIAL\main.py painel"
REM Reativacao de lead (COMERCIAL\main.py reativacao varrer/rotina) roda na VPS (deploy\systemd\kuster-reativacao-*).
REM NAO agendar aqui tambem: as mensagens sairiam em dobro.
REM seg a sex 10h (pedido do Dr. Alvaro, 10/12/2026): e-mail de deposito judicial (Gmail pelo conector do
REM Claude Code) vira tarefa importante ao responsavel do card no ADVBOX. So nesta maquina, nada na VPS.
REM Olha 5 dias (cobre fim de semana e dia com o PC desligado); tarefa repetida nao e criada.
REM PC desligado as 10h: roda assim que ligar (StartWhenAvailable, ajustado logo abaixo).
call :tarefa "Controladoria - depositos judiciais"        WEEKLY   "MON,TUE,WED,THU,FRI" 10:00  controladoria_depositos          "CONTROLADORIA\main.py depositos --criar-tarefas --dias 5"
if "%MODO%"=="criar" powershell -NoProfile -Command "$s=New-ScheduledTaskSettingsSet -StartWhenAvailable; Set-ScheduledTask -TaskPath '\Küster\' -TaskName 'Controladoria - depositos judiciais' -Settings $s | Out-Null"
REM seg a sex 11h e 16h (pedido do Dr. Alvaro, 16/12/2026): recibo do acerto assinado na pasta do Drive (escaneado ou
REM digital) -> tarefa da Rita para lancar os honorarios + card encerrado. So nesta maquina (precisa do Drive G:).
call :tarefa "Financeiro - recibos assinados 11h"         WEEKLY   "MON,TUE,WED,THU,FRI" 11:00  financeiro_recibos               "FINANCEIRO\main.py recibo acompanhar --criar-tarefas"
call :tarefa "Financeiro - recibos assinados 16h"         WEEKLY   "MON,TUE,WED,THU,FRI" 16:00  financeiro_recibos               "FINANCEIRO\main.py recibo acompanhar --criar-tarefas"
if "%MODO%"=="criar" powershell -NoProfile -Command "$s=New-ScheduledTaskSettingsSet -StartWhenAvailable; foreach($h in '11h','16h'){ Set-ScheduledTask -TaskPath '\Küster\' -TaskName ('Financeiro - recibos assinados '+$h) -Settings $s | Out-Null }"
REM seg a sex 10h e 15h (pedido do Dr. Alvaro, 16/12/2026): e-mail de conversa sobre processo (acordo, pericia,
REM advogado da outra parte...) vira tarefa ao responsavel do card. Fora: intimacao/prazo de tribunal e deposito.
call :tarefa "Controladoria - emails processo 10h"        WEEKLY   "MON,TUE,WED,THU,FRI" 10:15  controladoria_emails             "CONTROLADORIA\main.py emails --criar-tarefas --dias 5"
call :tarefa "Controladoria - emails processo 15h"        WEEKLY   "MON,TUE,WED,THU,FRI" 15:00  controladoria_emails             "CONTROLADORIA\main.py emails --criar-tarefas --dias 5"
if "%MODO%"=="criar" powershell -NoProfile -Command "$s=New-ScheduledTaskSettingsSet -StartWhenAvailable; foreach($h in '10h','15h'){ Set-ScheduledTask -TaskPath '\Küster\' -TaskName ('Controladoria - emails processo '+$h) -Settings $s | Out-Null }"
REM seg a sex 8h e 14h (pedido do Dr. Alvaro, 10/12/2026): vigia de atos constritivos nos processos listados em
REM SAIDA\controladoria\vigia\processos.json (SYNC pelo Claude Code) -> tarefa ao Dr. Alvaro no card. So nesta maquina.
call :tarefa "Controladoria - vigia constricao 08h"       WEEKLY   "MON,TUE,WED,THU,FRI" 08:00  controladoria_vigia              "CONTROLADORIA\main.py vigia --criar-tarefas"
call :tarefa "Controladoria - vigia constricao 14h"       WEEKLY   "MON,TUE,WED,THU,FRI" 14:00  controladoria_vigia              "CONTROLADORIA\main.py vigia --criar-tarefas"
if "%MODO%"=="criar" powershell -NoProfile -Command "$s=New-ScheduledTaskSettingsSet -StartWhenAvailable; foreach($h in '08h','14h'){ Set-ScheduledTask -TaskPath '\Küster\' -TaskName ('Controladoria - vigia constricao '+$h) -Settings $s | Out-Null }"
call :tarefa "Controladoria - relatorio clientes dia 01"  MONTHLY  "1"                   08:00  controladoria_relatorio_clientes "CONTROLADORIA\main.py relatorio-clientes --dias 15"
call :tarefa "Controladoria - relatorio clientes dia 16"  MONTHLY  "16"                  08:00  controladoria_relatorio_clientes "CONTROLADORIA\main.py relatorio-clientes --dias 15"
call :tarefa "Financeiro - cobranca honorarios"           WEEKLY   "MON,TUE,WED,THU,FRI" 10:00  financeiro_cobranca              "FINANCEIRO\main.py cobranca --enviar"
REM DESATIVADA (sem Asaas por enquanto): reativar se o escritorio adquirir o Asaas
REM call :tarefa "Financeiro - inadimplencia"                 WEEKLY   "MON"                 08:00  financeiro_inadimplencia         "FINANCEIRO\main.py inadimplencia"
REM seg a sex 11h: o script so age no 1o dia util da semana (feriado na segunda -> terca), uma vez
call :tarefa "Financeiro - inadimplentes semana (ADVBOX)" WEEKLY   "MON,TUE,WED,THU,FRI" 11:00  financeiro_inadimplencia_semanal "FINANCEIRO\main.py inadimplencia-semanal --criar-tarefas --agendado"
call :tarefa "Financeiro - honorarios novos"              WEEKLY   "MON,TUE,WED,THU,FRI" 18:00  financeiro_honorarios_novos      "FINANCEIRO\main.py honorarios-novos"
call :tarefa "Financeiro - fechamento mes anterior"       MONTHLY  "5"                   08:00  financeiro_fechamento            "FINANCEIRO\main.py fechamento"

echo.
if "%MODO%"=="remover" (
  echo Pronto. Rotinas removidas.
  goto fim
)
if %ERROS% GTR 0 (
  echo ATENCAO: %ERROS% tarefa^(s^) nao foram criadas. Rode como Administrador
  echo ^(botao direito no arquivo ^> Executar como administrador^).
) else (
  echo Pronto. Conferir em: Agendador de Tarefas ^> Biblioteca ^> Küster
)
echo Logs de cada rotina: %PASTA%\logs\
echo Rodar uma rotina agora, para testar:  schtasks /Run /TN "Küster\Financeiro - inadimplencia"
goto fim

REM -----------------------------------------------------------------------------
REM :tarefa  NOME  FREQUENCIA  DIAS  HORA  LOG  COMANDO  [REPETICAO, ex.: "/RI 15 /DU 11:00"]
REM -----------------------------------------------------------------------------
:tarefa
if "%MODO%"=="remover" (
  schtasks /Delete /F /TN "Küster\%~1" >nul 2>&1 && echo   removida  %~1
  goto :eof
)
set "DIAS="
if not "%~3"=="" set "DIAS=/D %~3"
schtasks /Create /F /TN "Küster\%~1" /SC %~2 %DIAS% /ST %~4 %~7 /TR "\"%PASTA%\deploy\rodar_rotina.bat\" %~5 %~6" >nul
if errorlevel 1 (
  echo   FALHOU    %~1
  set /a ERROS+=1
) else (
  echo   OK        %~1  [%~2 %~3 %~4]
)
goto :eof

:fim
if not defined SEMPAUSA pause
endlocal
