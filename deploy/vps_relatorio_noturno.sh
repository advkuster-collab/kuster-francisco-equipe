#!/bin/sh
# Relatorio da manha da IA de pre-atendimento (systemd: kuster-relatorio-noturno, 8h30 de Brasilia).
#   1. gera SAIDA/pre_atendimento/relatorios/relatorio_ia_AAAA-MM-DD.html (so leitura: nada sai, nada muda no Grape)
#   2. copia para o Google Drive (rclone, remoto "gdrive"): pasta RELATORIO IA PRE-ATENDIMENTO
#      - o .html (abrir no navegador) e uma copia convertida em Google Docs (abre direto no Drive/celular)
# Sem o remoto "gdrive", o passo 2 e pulado sem erro.
cd "$(dirname "$0")/.." || exit 1
PY=.venv/bin/python
LOG=logs/relatorio_noturno.log
PASTA="gdrive:RELATORIO IA PRE-ATENDIMENTO"
mkdir -p logs
echo "=== $(date '+%d/%m/%Y %H:%M:%S') ===" >> "$LOG"

ARQ=$($PY COMERCIAL/relatorio_noturno.py "$@" 2>>"$LOG" | tee -a "$LOG" | tail -1)
STATUS=$?
[ -f "$ARQ" ] || { echo "   relatorio nao gerado." >> "$LOG"; exit 1; }

if rclone listremotes 2>/dev/null | grep -q '^gdrive:$'; then
  NOME=$(basename "$ARQ" .html)
  rclone copyto "$ARQ" "$PASTA/html/$NOME.html" >> "$LOG" 2>&1
  # Google Docs: apaga o do mesmo dia (rodar de novo nao duplica) e importa o html convertido
  rclone deletefile "$PASTA/$NOME.docx" >> /dev/null 2>&1
  if rclone copyto --drive-import-formats html "$ARQ" "$PASTA/$NOME.docx" >> "$LOG" 2>&1; then
    echo "   Drive: $NOME enviado." >> "$LOG"
  else
    echo "   Drive: FALHOU o envio." >> "$LOG"
  fi
else
  echo "   Drive: remoto gdrive nao configurado, relatorio so na VPS." >> "$LOG"
fi
exit $STATUS
