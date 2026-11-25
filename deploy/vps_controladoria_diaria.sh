#!/bin/sh
# Rotina diaria da controladoria na VPS (chamada pelo systemd: kuster-controladoria-varredura).
#   1. varredura do DJEN (so relatorio, nada sai do escritorio)
#   2. resumo para o painel (SAIDA/controladoria/painel/painel_controladoria.json)
#   3. copia o resumo para o Google Drive (rclone, remoto "gdrive", escopo drive.file)
# Sem o remoto "gdrive" configurado, o passo 3 e pulado sem erro.
cd "$(dirname "$0")/.." || exit 1
PY=.venv/bin/python
LOG=logs/controladoria_varredura.log
mkdir -p logs
echo "=== $(date '+%d/%m/%Y %H:%M:%S') ===" >> "$LOG"

$PY CONTROLADORIA/main.py varredura --dias 3 >> "$LOG" 2>&1
STATUS=$?
$PY CONTROLADORIA/main.py painel >> "$LOG" 2>&1

if rclone listremotes 2>/dev/null | grep -q '^gdrive:$'; then
  if rclone copyto SAIDA/controladoria/painel/painel_controladoria.json \
       "gdrive:PAINEL CONTROLADORIA/painel_controladoria.json" >> "$LOG" 2>&1; then
    echo "   Drive: painel atualizado." >> "$LOG"
  else
    echo "   Drive: FALHOU o envio do painel." >> "$LOG"
  fi
else
  echo "   Drive: remoto gdrive nao configurado, painel nao enviado." >> "$LOG"
fi
exit $STATUS
