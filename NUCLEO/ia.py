"""
Chamadas a IA (Claude) usadas por todos os modulos.

- json_por_schema(): resposta em JSON garantido por schema (triagem, extracao, classificacao)
- texto_longo(): texto corrido longo (pecas, notificacoes, relatorios)

Dois caminhos (IA_BACKEND no config/.env):
- "assinatura" (PADRAO, decisao do Dr. Alvaro em 16/11/2026): usa a assinatura do Claude pelo
  Claude Code em modo automatico (`claude -p`). Precisa do Claude Code logado na assinatura -
  na VPS, CLAUDE_CODE_OAUTH_TOKEN (gerado com `claude setup-token`).
- "api": chave propria da API (ANTHROPIC_API_KEY), cobrada a parte.

Modelos no config/.env: MODELO_TRIAGEM, MODELO_EXTRACAO, MODELO_PECAS.
"""
import base64
import json
import os
import shutil
import subprocess
import tempfile

MODELO_PECAS = os.getenv('MODELO_PECAS', 'claude-opus-5')
EXT_MIDIA = {'image/jpeg': '.jpg', 'image/png': '.png', 'image/webp': '.webp', 'image/gif': '.gif',
             'application/pdf': '.pdf'}


def backend():
    b = (os.getenv('IA_BACKEND') or 'assinatura').strip().lower()
    return 'api' if b == 'api' else 'assinatura'


# ------------------------------------------------------------------ assinatura (claude -p)

def _claude_bin():
    achado = shutil.which('claude')
    if not achado and os.path.exists(os.path.expanduser('~/.local/bin/claude')):
        achado = os.path.expanduser('~/.local/bin/claude')
    if not achado:
        raise SystemExit('ERRO: Claude Code (claude) nao encontrado para usar a assinatura. '
                         'Instale o Claude Code ou use IA_BACKEND=api.')
    return achado


def _assinatura(sistema, conteudo, modelo, schema=None, esforco=None, timeout=3600):
    """Uma chamada pelo Claude Code com a assinatura. Sem ferramentas, sem CLAUDE.md, sem MCP.
    Imagem/PDF (blocos base64) vira arquivo temporario que o Claude le com a ferramenta Read."""
    with tempfile.TemporaryDirectory(prefix='kf_ia_') as tmp:
        partes, arquivos = [], []
        for bloco in (conteudo if isinstance(conteudo, list) else [{'type': 'text', 'text': str(conteudo)}]):
            if bloco.get('type') == 'text':
                partes.append(bloco['text'])
            elif bloco.get('type') in ('image', 'document') and (bloco.get('source') or {}).get('type') == 'base64':
                src = bloco['source']
                caminho = os.path.join(tmp, f'anexo_{len(arquivos) + 1}{EXT_MIDIA.get(src.get("media_type"), ".bin")}')
                with open(caminho, 'wb') as f:
                    f.write(base64.b64decode(src['data']))
                arquivos.append(caminho)
        if arquivos:
            partes.insert(0, 'Anexos desta tarefa (leia com a ferramenta Read antes de responder):\n'
                          + '\n'.join(arquivos))
        arq_sistema = os.path.join(tmp, 'sistema.txt')
        with open(arq_sistema, 'w', encoding='utf-8') as f:
            f.write(sistema)
        cmd = [_claude_bin(), '-p', '--output-format', 'json', '--model', modelo,
               '--system-prompt-file', arq_sistema, '--no-session-persistence', '--strict-mcp-config',
               '--safe-mode', '--tools', 'Read' if arquivos else '']
        if arquivos:
            cmd += ['--allowedTools', 'Read', '--add-dir', tmp]
        if schema:
            cmd += ['--json-schema', json.dumps(schema, ensure_ascii=False)]
        env = dict(os.environ)
        env.pop('ANTHROPIC_API_KEY', None)          # garante a assinatura, nao a chave de API
        r = subprocess.run(cmd, input='\n\n'.join(partes), capture_output=True, text=True, encoding='utf-8',
                           cwd=tmp, env=env, timeout=timeout)
    try:
        saida = json.loads(r.stdout)
    except (json.JSONDecodeError, TypeError):
        raise RuntimeError(f'Claude Code (assinatura) falhou: {(r.stderr or r.stdout or "")[-500:]}')
    if saida.get('is_error') or saida.get('subtype') != 'success':
        raise RuntimeError(f"Claude Code (assinatura): {saida.get('subtype')} {str(saida.get('result'))[:400]}")
    if schema:
        if saida.get('structured_output') is not None:
            return saida['structured_output']
        return json.loads(saida.get('result') or '{}')
    return (saida.get('result') or '').strip()


# ------------------------------------------------------------------ API (chave propria)

def _cliente():
    import anthropic
    api_key = os.getenv('ANTHROPIC_API_KEY')
    if not api_key:
        raise SystemExit('ERRO: ANTHROPIC_API_KEY nao configurada em config/.env')
    return anthropic.Anthropic(api_key=api_key)


def _extras(modelo):
    # se o filtro de seguranca recusar, a propria API refaz no modelo de reserva
    if modelo.startswith('claude-opus-5') or modelo.startswith('claude-fable'):
        return {'extra_headers': {'anthropic-beta': 'server-side-fallback-2026-07-01'},
                'extra_body': {'fallbacks': 'default'}}
    return {}


def _conferir(resposta):
    if resposta.stop_reason == 'refusal':
        raise RuntimeError('A IA recusou a tarefa (stop_reason=refusal). Rodar de novo ou revisar a entrada.')
    if resposta.stop_reason == 'max_tokens':
        raise RuntimeError('A resposta da IA foi cortada (max_tokens). Aumentar o limite e rodar de novo.')


def json_por_schema(modelo, sistema, conteudo, schema, max_tokens=16000):
    if backend() == 'assinatura':
        return _assinatura(sistema, conteudo, modelo, schema=schema)
    with _cliente().messages.stream(
        model=modelo,
        max_tokens=max_tokens,
        system=[{'type': 'text', 'text': sistema, 'cache_control': {'type': 'ephemeral'}}],
        messages=[{'role': 'user', 'content': conteudo}],
        output_config={'format': {'type': 'json_schema', 'schema': schema}},
        **_extras(modelo),
    ) as stream:
        resposta = stream.get_final_message()
    _conferir(resposta)
    return json.loads(next(b.text for b in resposta.content if b.type == 'text'))


def texto_longo(sistema, conteudo, modelo=None, max_tokens=64000, esforco='high'):
    modelo = modelo or MODELO_PECAS
    if backend() == 'assinatura':
        return _assinatura(sistema, conteudo, modelo, esforco=esforco)
    with _cliente().messages.stream(
        model=modelo,
        max_tokens=max_tokens,
        system=[{'type': 'text', 'text': sistema, 'cache_control': {'type': 'ephemeral'}}],
        messages=[{'role': 'user', 'content': conteudo}],
        output_config={'effort': esforco},
        **_extras(modelo),
    ) as stream:
        resposta = stream.get_final_message()
    _conferir(resposta)
    return ''.join(b.text for b in resposta.content if b.type == 'text').strip()
