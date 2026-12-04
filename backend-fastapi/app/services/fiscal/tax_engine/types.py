# ---------------------------------------------------------------------------
# ARQUIVO: app/services/fiscal/tax_engine/types.py
# DESCRIÇÃO: DTOs puros (Pydantic) do motor de cálculo tributário.
#            SEM imports de modelos ORM ou frameworks web.
# ---------------------------------------------------------------------------

from decimal import Decimal
from typing import Optional

from pydantic import BaseModel


# ========================
# ENTRADA
# ========================

class ItemEntrada(BaseModel):
    """Dados de um item da venda para cálculo tributário."""

    numero_item: int
    produto_id: Optional[int] = None
    descricao: str

    quantidade: Decimal
    valor_unitario: Decimal       # reais
    valor_bruto: Decimal          # reais (quantidade × valor_unitario)
    desconto_item: Decimal        # reais (desconto do item)

    # Dados fiscais do produto
    ncm: Optional[str] = None
    cfop: Optional[str] = None
    # O CFOP que o sistema sugeriu, quando a conferência trocou (troca_cfop.py).
    # None = não houve troca e `cfop` é o sugerido.
    cfop_sugerido: Optional[str] = None
    origem_mercadoria: int = 0
    cst_icms: Optional[str] = None    # regime normal
    csosn: Optional[str] = None       # simples nacional

    # Alíquotas já resolvidas (produto override > UF default)
    aliquota_icms: Decimal = Decimal("0")
    # pCredSN do CSOSN 101/201, já resolvido (derivacao/credito_simples.py).
    # Separado de `aliquota_icms` de propósito: era a mesma coisa, e o crédito
    # saía com 18%. None no 101/201 = o motor recusa.
    aliquota_credito_simples: Optional[Decimal] = None
    reducao_base_icms: Decimal = Decimal("0")
    codigo_beneficio_fiscal: Optional[str] = None

    aliquota_pis: Decimal = Decimal("0")
    aliquota_cofins: Decimal = Decimal("0")
    cst_pis: str = "01"
    cst_cofins: str = "01"

    # --- DIFAL / operação interestadual a não contribuinte (TASK007) ---
    # None = operação interna, sem DIFAL — o caso de quase toda venda, e o
    # que mantém todo chamador existente intacto. O resolver preenche a partir
    # do perfil tributário; o engine só calcula quando a interestadual existe.
    difal_aliquota_interestadual: Optional[Decimal] = None
    difal_aliquota_interna_destino: Optional[Decimal] = None
    difal_percentual_fcp: Decimal = Decimal("0")
    difal_base_dupla: bool = False

    # --- ICMS-ST / operação interestadual a contribuinte (TASK008) ---
    # Preenchido pelo resolver quando o destinatário tem IE e a regra do
    # perfil tem MVA. `st_mva` presente é o que liga o ramo ST do engine e o
    # que autoriza CST 10/70 e CSOSN 201/202.
    st_aliquota_interestadual: Optional[Decimal] = None
    st_aliquota_interna_destino: Optional[Decimal] = None
    st_mva: Optional[Decimal] = None
    st_reducao_base: Optional[Decimal] = None


class DadosNota(BaseModel):
    """Dados globais da nota para rateio e configuração."""

    uf_emitente: str
    simples_nacional: bool

    frete: Decimal = Decimal("0")
    seguro: Decimal = Decimal("0")
    outras_despesas: Decimal = Decimal("0")
    desconto_nota: Decimal = Decimal("0")

    excluir_icms_base_pis_cofins: bool = False  # STF Tema 69


# ========================
# SAÍDA
# ========================

class ImpostosItem(BaseModel):
    """Resultado do cálculo tributário para um item."""

    numero_item: int
    # CFOP da OPERAÇÃO (derivado no resolver: 5xxx interna, 6xxx interestadual).
    # O payload_builder (TASK009) passa a ler daqui, não do cfop_padrao do produto.
    cfop: Optional[str] = None
    cfop_sugerido: Optional[str] = None

    # Rateio
    valor_frete: Decimal
    valor_seguro: Decimal
    valor_outras_despesas: Decimal
    valor_desconto: Decimal         # item + rateio da nota

    # ICMS
    icms_origem: int
    icms_situacao_tributaria: str
    icms_modalidade_base_calculo: int = 0  # 0 = Margem Valor Agregado (%)
    icms_base_calculo: Decimal
    icms_aliquota: Decimal
    icms_valor: Decimal
    icms_reducao_base: Optional[Decimal] = None
    icms_codigo_beneficio_fiscal: Optional[str] = None

    # CSOSN 101 específico
    icms_aliquota_credito_simples: Optional[Decimal] = None
    icms_valor_credito_simples: Optional[Decimal] = None

    # DIFAL / ICMSUFDest — None em operação interna. O payload_builder
    # (TASK009) lê daqui para montar o grupo <ICMSUFDest>.
    difal_base_calculo: Optional[Decimal] = None
    difal_aliquota_interestadual: Optional[Decimal] = None
    difal_aliquota_interna_destino: Optional[Decimal] = None
    difal_valor: Optional[Decimal] = None            # ICMS devido à UF de destino
    # ICMS próprio pela interestadual (memória de cálculo). NÃO é o
    # vICMSUFRemet do XML, que é zero desde 2019 — ver payload/itens.py.
    difal_valor_remetente: Optional[Decimal] = None
    fcp_base_calculo: Optional[Decimal] = None
    fcp_aliquota: Optional[Decimal] = None
    fcp_valor: Optional[Decimal] = None

    # ICMS-ST — None sem substituição. Entra no vNF (ver consolidador).
    icms_st_modalidade_base_calculo: int = 4  # 4 = Margem Valor Agregado (%)
    icms_st_base_calculo: Optional[Decimal] = None
    icms_st_aliquota: Optional[Decimal] = None
    icms_st_valor: Optional[Decimal] = None
    icms_st_mva: Optional[Decimal] = None
    icms_st_reducao_base: Optional[Decimal] = None

    # PIS
    pis_situacao_tributaria: str
    pis_base_calculo: Decimal
    pis_aliquota: Decimal
    pis_valor: Decimal

    # COFINS
    cofins_situacao_tributaria: str
    cofins_base_calculo: Decimal
    cofins_aliquota: Decimal
    cofins_valor: Decimal

    # IPI (não calculado — comércio/serviços)
    ipi_situacao_tributaria: str
    ipi_codigo_enquadramento: str


class TotaisNota(BaseModel):
    """Totais consolidados do cabeçalho da NF-e."""

    base_calculo_icms: Decimal
    valor_icms: Decimal
    valor_pis: Decimal
    valor_cofins: Decimal

    # Interestadual (DIFAL/FCP). Ficam FORA de valor_total_nota: são tributos
    # partilhados informados em <ICMSUFDest>, não custo do produto.
    valor_difal: Decimal = Decimal("0")
    valor_fcp: Decimal = Decimal("0")
    base_calculo_fcp: Decimal = Decimal("0")

    # ICMS-ST (vBCST / vST). Ao contrário do DIFAL, SOMA no valor_total_nota.
    base_calculo_icms_st: Decimal = Decimal("0")
    valor_icms_st: Decimal = Decimal("0")

    valor_frete: Decimal
    valor_seguro: Decimal
    valor_desconto: Decimal
    valor_outras_despesas: Decimal

    valor_total_produtos: Decimal
    valor_total_nota: Decimal


class ResultadoCalculo(BaseModel):
    """Resultado completo do cálculo tributário."""

    itens: list[ImpostosItem]
    totais: TotaisNota
