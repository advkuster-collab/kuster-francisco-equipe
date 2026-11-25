#!/bin/sh
# Comercial do caminhoneiro na VPS (systemd: kuster-pre-atendimento / kuster-followup).
#   vps_comercial.sh pre        pre-atendimento pela IA (lead novo em LIGAR) - roda a cada minuto
#   vps_comercial.sh followup   follow-up do POP 004 - roda de 15 em 15 min
# Faltando credencial, registra no log e sai sem erro.
cd "$(dirname "$0")/.." || exit 1
ACAO="${1:-followup}"
PY=.venv/bin/python
LOG=logs/comercial_$ACAO.log
mkdir -p logs
valor() { grep -E "^$1=" config/.env 2>/dev/null | tail -1 | cut -d= -f2-; }

if [ -z "$(valor GRAPE_TOKEN)" ]; then
  echo "$(date '+%d/%m %H:%M') GRAPE_TOKEN vazio: nada feito." >> "$LOG"; exit 0
fi
if [ "$ACAO" = "pre" ]; then
  if [ "$(valor IA_BACKEND)" = "api" ]; then
    [ -z "$(valor ANTHROPIC_API_KEY)" ] && { echo "$(date '+%d/%m %H:%M') sem ANTHROPIC_API_KEY: nada feito." >> "$LOG"; exit 0; }
  else
    TOKEN_CC="$(valor CLAUDE_CODE_OAUTH_TOKEN)"
    if [ -z "$TOKEN_CC" ]; then
      # so registra uma vez por hora para o log nao crescer (roda a cada minuto)
      [ "$(date +%M)" = "00" ] && echo "$(date '+%d/%m %H:%M') CLAUDE_CODE_OAUTH_TOKEN vazio (assinatura): nada feito." >> "$LOG"
      exit 0
    fi
    export CLAUDE_CODE_OAUTH_TOKEN="$TOKEN_CC"
    export PATH="$HOME/.local/bin:$PATH"
  fi
  CMD="COMERCIAL/main.py pre rodar --enviar"
else
  CMD="COMERCIAL/main.py followup rodar --enviar"
fi

SAIDA=$(flock -n "/run/kuster-$ACAO.lock" $PY $CMD 2>&1)
# log so quando aconteceu algo (a passada vazia nao escreve nada)
if [ -n "$SAIDA" ]; then
  { echo "=== $(date '+%d/%m/%Y %H:%M:%S') ==="; echo "$SAIDA"; } >> "$LOG"
fi
exit 0
