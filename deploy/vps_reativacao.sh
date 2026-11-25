#!/bin/sh
# Reativacao de lead na VPS (chamado pelo systemd: kuster-reativacao-varrer / kuster-reativacao-rotina).
#   vps_reativacao.sh varrer   card novo em "Reativação do lead": gravacao, resumo, pasta e nota interna
#   vps_reativacao.sh rotina   manda as mensagens dos planos APROVADOS na hora certa
# Confere antes: Drive montado (rclone), chave da Anthropic e token do GrapeCRM. Faltando algo,
# registra no log e sai sem erro (nada e feito pela metade).
cd "$(dirname "$0")/.." || exit 1
ACAO="${1:-varrer}"
PY=.venv/bin/python
LOG=logs/reativacao_$ACAO.log
mkdir -p logs
echo "=== $(date '+%d/%m/%Y %H:%M:%S') ===" >> "$LOG"

valor() { grep -E "^$1=" config/.env 2>/dev/null | tail -1 | cut -d= -f2-; }
CAMPANHA="$(valor CAMPANHA_CAMINHONEIROS)"
if [ -z "$CAMPANHA" ] || [ ! -d "$CAMPANHA/008 - VENDEDOR" ]; then
  echo "   Drive nao montado ou CAMPANHA_CAMINHONEIROS errado ($CAMPANHA): nada feito." >> "$LOG"; exit 0
fi
# IA pela assinatura do Claude (padrao): Claude Code com CLAUDE_CODE_OAUTH_TOKEN (claude setup-token).
# Com IA_BACKEND=api, a chave ANTHROPIC_API_KEY.
if [ "$ACAO" = "varrer" ]; then
  if [ "$(valor IA_BACKEND)" = "api" ]; then
    [ -z "$(valor ANTHROPIC_API_KEY)" ] && { echo "   ANTHROPIC_API_KEY vazia: nada feito." >> "$LOG"; exit 0; }
  else
    TOKEN_CC="$(valor CLAUDE_CODE_OAUTH_TOKEN)"
    [ -z "$TOKEN_CC" ] && { echo "   CLAUDE_CODE_OAUTH_TOKEN vazio (assinatura do Claude): nada feito." >> "$LOG"; exit 0; }
    export CLAUDE_CODE_OAUTH_TOKEN="$TOKEN_CC"
    export PATH="$HOME/.local/bin:$PATH"
  fi
fi
if [ -z "$(valor GRAPE_TOKEN)" ]; then
  echo "   GRAPE_TOKEN vazio no config/.env: nada feito." >> "$LOG"; exit 0
fi

# as duas acoes mexem no mesmo registro: uma de cada vez. A transcricao pode demorar, entao o
# varrer nao espera (pula se o anterior ainda roda) e a rotina espera ate 10 min.
if [ "$ACAO" = "varrer" ]; then ESPERA="-n"; else ESPERA="-w 600"; fi
flock $ESPERA /run/kuster-reativacao.lock $PY COMERCIAL/main.py reativacao "$ACAO" --enviar >> "$LOG" 2>&1
STATUS=$?
[ $STATUS -eq 1 ] && echo "   (outra execucao ainda rodando ou erro: ver acima)" >> "$LOG"
exit 0
