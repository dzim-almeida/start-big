# ERP: mandar o `cIndOp` (indicador da operação) na NFS-e

_Escrito em 26/12/2026, a partir do primeiro teste do NotaBig na produção restrita._

## Por quê

O NotaBig emitiu a primeira NFS-e de teste na produção restrita em 26/12/2026.
A Sefin recusou a DPS com o erro abaixo:

> **E0860** – É obrigatório informar cIndOp quando houver indicação de
> tributação IBS/CBS conforme consulta à calculadora IBS/CBS.

- **MEI também precisa:** com o IBS/CBS no CST `000` (tributação integral),
  o `cIndOp` é obrigatório.
- **O ERP não manda hoje:** só envia o CST e o cClassTrib.
- **O NotaBig recusa antes:** sem o campo, ele devolve `422` com `E0860` e
  não manda a nota para a Sefin.

Valores para o serviço 14.01 / NBS 1.2001.10.00 (Anexo VIII oficial):

| Código | Quando usar |
|---|---|
| `050101` | serviço feito **no estabelecimento** do prestador (padrão da loja) |
| `050102` | serviço feito **em outro local** (ex.: na casa do cliente) |

No pedido para a plataforma/NotaBig, o nome do campo é
**`codigo_indicador_operacao`**. É o mesmo nome do pedido da Focus. São 6
dígitos, em texto.

## O que mudar

### 1. Banco: migration Alembic nova

- Arquivo novo em `backend-fastapi/alembic/versions/`, no mesmo estilo da
  `n5f0s3rv1c02_nfse_configuracao.py`: cria a coluna só se ela não existir,
  com `ALTER TABLE ADD COLUMN`, sem recriar a tabela.
- `down_revision` = a cabeça atual. Confira com `alembic heads` antes.
- Coluna: `empresa_fiscal_settings.nfse_ibs_cbs_cind_op`, tipo `VARCHAR(6)`,
  aceita vazio (NULL).
- Migração de dados: nenhuma. A coluna nasce NULL.
- `downgrade`: remove a coluna, igual à `n5f0s3rv1c02`.

### 2. Model

Em `backend-fastapi/app/db/models/empresa_fiscal_settings.py`, logo depois de
`nfse_ibs_cbs_cclass`:

```python
nfse_ibs_cbs_cind_op: Mapped[Optional[str]] = mapped_column(
    String(6), nullable=True,
    doc="cIndOp padrão (indicador da operação, 6 dígitos). Obrigatório com CST 000 "
        "(E0860 da Sefin, também para MEI). 050101 = no estabelecimento; 050102 = em outro local.",
)
```

### 3. Schema da configuração

Em `backend-fastapi/app/schemas/fiscal/nfse.py`:

- Adicione o campo depois de `nfse_ibs_cbs_cclass`:
  ```python
  nfse_ibs_cbs_cind_op: Optional[str] = Field(None, description="cIndOp padrão (6 dígitos, ex.: 050101).")
  ```
- Adicione um validador no mesmo padrão do `_cclass`:
  ```python
  @field_validator("nfse_ibs_cbs_cind_op", mode="before")
  @classmethod
  def _cind_op(cls, v):
      if v in (None, ""):
          return None
      d = re.sub(r"\D", "", str(v))
      if len(d) != 6:
          raise ValueError("cIndOp deve ter 6 dígitos")
      return d
  ```

### 4. Envio na nota

Em `backend-fastapi/app/services/fiscal/nfse/payload.py`, no bloco do IBS/CBS
(perto da linha 177):

```python
cst = ...      # (como já está)
cclass = ...   # (como já está)
if cst and cclass:
    dps["ibs_cbs_situacao_tributaria"] = cst
    dps["ibs_cbs_classificacao_tributaria"] = cclass
    # cIndOp: obrigatório com CST 000, também para MEI (E0860 da Sefin, 26/12/2026).
    # Nos outros CST não foi conferido; mandar onde a Sefin não espera dá E0859.
    cind_op = getattr(fiscal_settings, "nfse_ibs_cbs_cind_op", None)
    if cst == "000":
        dps["codigo_indicador_operacao"] = cind_op or "050101"
```

- Se a configuração estiver vazia, o fallback `"050101"` evita a recusa. Se
  preferir não ter padrão escondido, troque o fallback por uma pendência na
  tela de emissão ("preencha o indicador da operação na configuração da
  NFS-e").
- Só vai com CST `000`, que é o único caso conferido.

### 5. Tela de configuração

**Tipos** (`frontend/src/modules/fiscal/types/fiscal.types.ts`, perto da
linha 793): adicione

```ts
nfse_ibs_cbs_cind_op: string | null;
```

**Modal** (`frontend/src/modules/fiscal/components/nfse/NfseConfiguracaoModal.vue`):

- No `form` inicial (perto da linha 51):
  ```ts
  nfse_ibs_cbs_cind_op: null,
  ```
- No envio (perto da linha 78):
  ```ts
  nfse_ibs_cbs_cind_op: form.value.nfse_ibs_cbs_cind_op || null,
  ```
- No bloco "IBS/CBS padrão", depois de "Classificação tributária":
  ```vue
  <BaseInput v-model="form.nfse_ibs_cbs_cind_op" label="Indicador da operação (cIndOp)"
             placeholder="Ex: 050101" inputmode="numeric" />
  ```
- Embaixo, uma ajuda curta: *"050101 = serviço feito no seu estabelecimento;
  050102 = em outro local. Obrigatório com CST 000."*
- A grade é de 2 colunas. Com 3 campos, use `sm:grid-cols-3` ou deixe o
  terceiro na linha de baixo.

O `frontend/dist` é gerado pelo build: não edite à mão.

### 6. Testes

Em `backend-fastapi/test/api/v1/test_nfse_os.py`:

1. **Ajustar `test_configuracao_nasce_no_comportamento_da_fase_1`:** o JSON
   esperado ganha `"nfse_ibs_cbs_cind_op": None`.
2. **Teste novo `test_cind_op_vai_com_cst_000`:**
   - PUT na configuração com `nfse_ibs_cbs_cst="000"`,
     `nfse_ibs_cbs_cclass="000001"` e `nfse_ibs_cbs_cind_op="050102"`;
   - emite;
   - confere que
     `plataforma.enviados[0][1]["codigo_indicador_operacao"] == "050102"`.
3. **Teste novo `test_cst_000_sem_cind_op_usa_050101`:** só CST e cClassTrib
   configurados; confere que o pedido sai com `"050101"`. Se escolher a
   pendência no lugar do fallback, o teste confere a pendência.
4. **Teste novo `test_cind_op_invalido_e_recusado`:** PUT com `"0501"` deve
   dar `422`.
5. **Conferir o teste existente
   `test_ibs_cbs_padrao_entra_quando_o_servico_nao_tem`:** se ele compara o
   pedido inteiro, inclua o `codigo_indicador_operacao`.

## Como conferir no fim

1. Testes do ERP passando.
2. Rode a migration no banco do ERP.
3. Na tela **Fiscal → NFS-e → ⚙ Configuração**, preencha `050101` e salve.
   Reabra e veja se o valor ficou.
4. Teste na produção restrita, junto com o NotaBig: a nota deve voltar
   AUTORIZADA, sem E0860.

## Fora do escopo

- **cIndOp por serviço:** um campo no cadastro do serviço, para quem faz
  parte dos serviços fora da loja. Fica para depois, se precisar.
- **cIndOp para outros CST** (200, 4xx...): não foi conferido. Só depois de
  um teste na restrita.

O NotaBig já está pronto para receber o campo: ele aceita
`codigo_indicador_operacao` desde o item A (plano 0008).
