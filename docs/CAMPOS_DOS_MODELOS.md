# Campos dos modelos (DOCS_MODELOS/)

Os modelos .docx são preenchidos trocando `{{CAMPO}}` pelo valor do caso. Para usar um modelo
oficial do escritório, basta salvar o .docx em `DOCS_MODELOS/` com o mesmo nome e trocar os dados
variáveis por estes marcadores.

## Do cliente
| Campo | De onde vem |
|---|---|
| `{{NOME}}` | CNH/RG (maiúsculo) |
| `{{CPF}}` | CNH/RG, validado pelo dígito |
| `{{RG}}` / `{{ORGAO_EMISSOR}}` | CNH/RG |
| `{{NACIONALIDADE}}` | CNH/RG |
| `{{ESTADO_CIVIL}}` / `{{PROFISSAO}}` | cadastro do comercial |
| `{{ENDERECO_COMPLETO}}` | cadastro |
| `{{TELEFONE}}` / `{{EMAIL}}` | cadastro |

## Do caso
| Campo | De onde vem |
|---|---|
| `{{RECLAMADA}}` | cadastro, ou a empresa que a triagem identificou |
| `{{OBJETO}}` | montado a partir da reclamada |
| `{{NUMERO_CONTRATO}}` | sequencial automático por ano |
| `{{HONORARIOS_ENTRADA}}` / `{{HONORARIOS_PAGAMENTO}}` / `{{HONORARIOS_EXITO}}` | cadastro ou triagem |

## Do escritório
| Campo | De onde vem |
|---|---|
| `{{OUTORGADOS}}` | `config/escritorio.py` → `OUTORGADOS` |
| `{{TITULAR_NOME}}` / `{{TITULAR_OAB}}` | `config/escritorio.py` → `TITULAR` |
| `{{ESCRITORIO_CNPJ}}` / `{{ESCRITORIO_ENDERECO}}` / `{{ESCRITORIO_EMAIL}}` | `config/escritorio.py` |
| `{{CIDADE_UF}}` / `{{DATA_EXTENSO}}` | automático |

Campo sem valor vira `[CONFERIR]` e **trava o envio para assinatura**.
