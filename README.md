# Küster & Francisco Advocacia - sistema de automações

Sistema do escritório **Küster & Francisco Advocacia e Consultoria Jurídica** (Ituporanga/SC)
para ações trabalhistas de motorista profissional: do lead que chega do anúncio até a minuta da
inicial na mesa da advogada.

- **Como instalar e usar:** [`docs/COMECE_AQUI.md`](docs/COMECE_AQUI.md)
- **O que ainda falta configurar:** [`docs/ONBOARDING.md`](docs/ONBOARDING.md)
- **Regras do projeto:** [`CLAUDE.md`](CLAUDE.md)

```
git clone https://github.com/pabadvogados-hub/kuster-francisco-advocacia.git
cd kuster-francisco-advocacia
deploy\instalar_windows.bat
copy config\.env.example config\.env
python CONTRATACAO/main.py exemplo
```

Este repositório tem **só o código**. Nenhum dado de cliente, nenhuma credencial e nenhuma peça
real do escritório ficam aqui: pastas de cliente, `config/.env` e saídas são bloqueadas pelo
`.gitignore`.

A automação **não protocola** e **não envia nada** sem a pessoa mandar.
