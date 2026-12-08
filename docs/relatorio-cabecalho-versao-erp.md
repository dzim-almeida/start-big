# Relatório da implementação: cabeçalho `X-ERP-Versao` e tratamento do 426

- **Branch:** `claude/cabecalho-versao-erp` (commit `bf30d30`, enviada ao remoto)
- **Checklist de origem:** `docs/erp-cabecalho-versao.md` (repositório `plataformaADM`, branch `feat/plataforma`)
- **Sem PR aberto e sem versão/release publicada.**

## 1. Resumo

O ERP agora manda o cabeçalho `X-ERP-Versao` em **toda** chamada à API da plataforma (inclusive as sem token: conectar, login, heartbeat) e trata a resposta **426 `ERP_DESATUALIZADO`** decidindo pelo campo `codigo`, nunca pelo texto. A URL base da API passou a ser configurável por variável de ambiente (`API_PLATAFORMA_URL`), sem editar código.

Testes: `backend-fastapi/test/services/test_plataforma_api.py` → **33 passaram**. A suíte completa não foi rodada, a pedido.

## 2. Pendência que depende de você

**Qual é o número da versão do ERP?**

Não existe tela "Sobre" no código, e a versão aparece em lugares sem relação entre si:

| Onde | Valor |
|---|---|
| `frontend/package.json` | `0.1.0` |
| `frontend/src-tauri/Cargo.toml` e `tauri.conf.json` | `0.1.0` |
| `backend-fastapi/app/main.py` (FastAPI) | `1.0.0` |

Sem um número confirmado, criei a constante num lugar só, com um **placeholder `0.0.0`**: `backend-fastapi/app/core/versao_erp.py`. Enquanto isso não for trocado, toda chamada sai com `0.0.0`, e uma plataforma com versão mínima configurada responderá 426. Para definir, basta editar a linha `VERSAO_DO_ERP = "..."` (formato `MAIOR.MENOR.CORRECAO`, ex.: `2.14.0`).

## 3. Plano seguido

1. Versão em um lugar só, validada no formato `MAIOR.MENOR.CORRECAO`.
2. Um helper único para URL base, cabeçalhos e checagem do 426.
3. URL base configurável pelo `Settings` que já existia.
4. Cabeçalho e checagem do 426 aplicados em todos os pontos de chamada.
5. Um handler central que devolve o 426 ao frontend.

## 4. Arquivos alterados

Caminhos relativos a `backend-fastapi/`.

### Novos

| Arquivo | O que faz |
|---|---|
| `app/core/versao_erp.py` | Constante `VERSAO_DO_ERP` (placeholder `0.0.0`). Único lugar onde a versão é escrita. |
| `app/services/plataforma_api.py` | Centro da mudança (detalhado abaixo). |
| `test/services/test_plataforma_api.py` | Os 33 testes. |

**`plataforma_api.py`:**

- `URL_BASE_PLATAFORMA`: lê `settings.API_PLATAFORMA_URL` e tira a `/` final.
- `cabecalhos_da_api(token=None)`: monta `X-ERP-Versao` e, quando há token, `Authorization: Bearer ...`. Usa `is not None` para preservar o comportamento antigo do cliente fiscal (token vazio gera `"Bearer "`).
- `validar_formato_versao()`: roda ao importar o módulo. Se alguém escrever `v2.14.0` ou `2.14.0-beta`, o ERP nem sobe.
- `ErpDesatualizado` e `checar_426(response)`: levantam a exceção só quando o status é 426 **e** `codigo == "ERP_DESATUALIZADO"`. A mensagem vem do campo `message` da resposta, com um texto padrão de reserva. Um 426 com outro `codigo`, ou sem corpo JSON, é ignorado.

### Alterados

| Arquivo | Mudança |
|---|---|
| `app/core/config.py` | Novo campo `API_PLATAFORMA_URL` no `Settings`, padrão `https://api.startbig.com.br`. Não existia configuração de URL da plataforma, então foi criada. |
| `app/core/exceptions.py` | Handler que converte `ErpDesatualizado` em resposta **426** com `{"error", "codigo": "ERP_DESATUALIZADO", "detail": <mensagem>}`. |
| `app/services/licenca/constantes.py` | As 7 URLs fixas viraram `f"{URL_BASE_PLATAFORMA}/..."`. |
| `app/services/cloud/_constants.py` | `API_BASE` passou a usar a base configurável. |
| `app/services/licenca/renovacao.py` | `API_BASE` configurável. `_chamar` e a revalidação mandam o cabeçalho e checam o 426. |
| `app/services/licenca/terminal.py` | Conectar e desconectar com o cabeçalho. Conectar checa o 426. |
| `app/services/licenca/validacao.py` | Conectar com o cabeçalho e checagem do 426. |
| `app/services/licenca/sincronizacao.py` | Heartbeat e validar com o cabeçalho e checagem do 426. |
| `app/services/licenca/cadastro.py` | Auto-cadastro e chave pública com o cabeçalho e checagem do 426. O laço de tentativas deixa o aviso passar sem retentar. |
| `app/services/licenca/transferencia.py` | Login da conta e desativação com o cabeçalho e checagem do 426. |
| `app/services/cloud/_http.py` | Chamadas de backup montam os cabeçalhos pelo helper (versão + token) e checam o 426. |
| `app/services/fiscal/http/client_startbig.py` | `self.headers` vem do helper; `base_url` usa a URL configurável; as 16 chamadas HTTP checam o 426. |

### Correção necessária para o 426 não ser engolido

Dois pontos transformavam qualquer erro em mensagem genérica, o que anularia o aviso:

- Os **28 `except Exception`** do cliente fiscal. Cada um recebeu `except ErpDesatualizado: raise` antes.
- O laço de retentativas do `cadastro.py`, que repetiria 3 vezes e terminaria num 503 genérico.

## 5. Como o 426 chega ao usuário

1. A plataforma responde `426` com `{"codigo": "ERP_DESATUALIZADO", "message": "Atualize o StartBIG para continuar."}`.
2. O ponto de chamada executa `checar_426`, que levanta `ErpDesatualizado` com a mensagem recebida.
3. A exceção sobe até o handler de `core/exceptions.py`.
4. O frontend recebe `426` com `codigo` e `detail` (a mensagem da plataforma).

## 6. Testes: o que provam

- O helper manda a versão com e sem token.
- O formato é validado: `v2.14.0`, `2.14.0-beta`, `2.14`, `2.14.0.1`, vazio e `2.14.0\n` são recusados.
- Chamadas reais de módulos diferentes (fiscal, licença, renovação, nuvem) saem com o cabeçalho, contra um servidor HTTP falso (`httpx.MockTransport`). Fiscal e nuvem levam o token junto, e a chave pública não leva `Authorization`.
- O 426 sobe com a mensagem **da resposta**, usando uma mensagem diferente da oficial para provar que o texto não é fixo.
- Um 426 com o texto oficial mas outro `codigo` **não** é tratado como aviso.
- Outros status (200, 201, 400, 401, 403, 500) e 426 sem JSON não levantam nada.
- O handler devolve 426 com `codigo` e mensagem.
- **Trava para o futuro:** um teste varre `app/services/` e falha se aparecer uma chamada `client.get/post/put/...` sem `headers=` (exceto `cloud/upload.py` e `cloud/download.py`, ver seção 8).

Também foi conferido fora dos testes: com `API_PLATAFORMA_URL=https://meu-teste.onrender.com/`, todas as URLs (licença, login, backup, planos e cliente fiscal) passam a apontar para ela.

## 7. Como testar

Testes automatizados:

```bash
cd backend-fastapi
python -m pytest test/services/test_plataforma_api.py -q
```

Subir o ERP em desenvolvimento apontando para a Render:

```bash
API_PLATAFORMA_URL=https://SEU-SERVICO.onrender.com fastapi dev app/main.py
```

Chamada direta à plataforma com `curl`:

```bash
curl -i https://SEU-SERVICO.onrender.com/erp/chave-publica -H "X-ERP-Versao: 0.0.0"
```

Equivalente em Python, que mostra também o 426:

```python
import httpx

r = httpx.get(
    "https://SEU-SERVICO.onrender.com/erp/chave-publica",
    headers={"X-ERP-Versao": "0.0.0"},
)
print(r.status_code, r.json())  # no 426 vem {"codigo": "ERP_DESATUALIZADO", "message": "..."}
```

## 8. O que NÃO foi verificado ou ficou de fora

- **Chamada real à plataforma na Render.** Tudo foi testado contra um servidor falso. Falta a URL que você vai configurar e a conferência de que o relatório da plataforma enxerga a versão.
- **Oferta de atualização na tela.** O backend devolve o 426 com `codigo` e mensagem, mas o frontend ainda não os trata. Não mexi nele (fora do escopo pedido).
- **`desconectar` do `terminal.py`.** Leva o cabeçalho, mas não checa o 426, porque seu `except Exception` é de "melhor esforço". O 426 aparece na próxima chamada de conectar/validar.
- **`cloud/upload.py` e `cloud/download.py`.** Falam com URLs pré-assinadas do armazenamento, não com a API, então não levam o cabeçalho de propósito.
- **Laços em segundo plano** (heartbeat e renovação). O 426 sobe como exceção e depende do tratamento do laço que os chama. Não conferi esse tratamento.
- **Suíte completa de testes.** Não foi rodada, a pedido.
- **Ambiente de teste.** Foi criado um ambiente virtual fora do repositório para instalar o `requirements.txt` e rodar os testes.

## 9. Problemas observados e não corrigidos

- **Import circular pré-existente:** importar `app.services.licenca` sozinho falha em `app.db.models` (`cannot import name 'Usuario'`). Confirmei que o erro acontece também sem as minhas mudanças. Só funciona se `app.main` for carregado antes.
- **Versão sem fonte única:** `package.json`, `Cargo.toml`, `tauri.conf.json` e o FastAPI têm números sem relação entre si. Vale decidir qual é a fonte oficial.

## 10. Observação sobre o commit

A mensagem de commit termina somente com a linha `Claude-Session: https://claude.ai/code/session_01JH4Pa3BtjKanriVqm7tUpk`, como você pediu, sem nome de modelo. Esse ID é diferente do ID de sessão informado pelo ambiente.
