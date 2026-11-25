' Roda ao entrar no Windows (copiado para a pasta Inicializar pelo agendar_tarefas_windows.bat).
' Espera 3 minutos (rede e Drive subirem) e gera o painel do escritorio, escondido.
' O proprio comando so gera uma vez por dia (--uma-vez-por-dia).
Set sh = CreateObject("WScript.Shell")
pasta = CreateObject("Scripting.FileSystemObject").GetParentFolderName(CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName))
If InStr(LCase(WScript.ScriptFullName), "startup") > 0 Or InStr(LCase(WScript.ScriptFullName), "inicializar") > 0 Then pasta = "C:\automacao"
WScript.Sleep 180000
sh.Run """" & pasta & "\deploy\rodar_rotina.bat"" gestao_escritorio GESTAO\main.py escritorio --sem-abrir --uma-vez-por-dia", 0, False
