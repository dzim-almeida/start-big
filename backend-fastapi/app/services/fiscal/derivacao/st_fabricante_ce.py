# ---------------------------------------------------------------------------
# ARQUIVO: services/fiscal/derivacao/st_fabricante_ce.py
# DESCRICAO: Fabricante do Ceara que recolhe o ICMS-ST em DAE (Decreto CE
#            32.900/2018), na NF-e de venda do Simples Nacional.
#
# ORIGEM: orientacao do contador da marcenaria do Junior, em 05/11/2026 (CNAE
# 3101-2/00): 5401 dentro do CE e 6401 para outros estados, com CSOSN 500 e sem
# valor de ST na nota. O imposto retido e pago fora da nota, em DAE.
#
# A regra nasce DESLIGADA e so alcanca o item que o cadastro marca como 5401 (ou
# 6401) + CSOSN 500. Com a opcao desligada, a nota e a mesma de antes.
#
# Venda a nao contribuinte de outro estado fica RECUSADA: a orientacao nao trata
# esse caso, e o motor nao chuta situacao tributaria.
# ---------------------------------------------------------------------------

from typing import Any

CSOSN_ST_RECOLHIDA = "500"
SUFIXO_PRODUCAO_COM_ST = "401"
CFOP_INTERNO_ST_RECOLHIDA = "5401"

# Art. 6, par. 1: vale so para as operacoes internas.
TEXTO_NOTA_OPERACAO_INTERNA = "ICMS retido por substituicao tributaria, Decreto 32.900/2018"


def opcao_ligada(fiscal_settings: Any) -> bool:
    """Se a loja ligou a opcao. Sem configuracao, esta desligada."""
    return bool(getattr(fiscal_settings, "nfe_st_fabricante_ce", False))


def item_com_st_recolhida(fiscal: Any, simples_nacional: bool) -> bool:
    """Se o item e o caso da regra: 5401 ou 6401 + CSOSN 500, no Simples."""
    if not simples_nacional or fiscal is None:
        return False
    cfop = getattr(fiscal, "cfop_padrao", None) or ""
    return getattr(fiscal, "csosn", None) == CSOSN_ST_RECOLHIDA and cfop[1:] == SUFIXO_PRODUCAO_COM_ST


CAMINHO_DA_OPCAO = "Dados da Empresa > Emissão de Notas Fiscais > Configurar Emissão Estadual"


def dica_para_o_fabricante(fiscal: Any, simples_nacional: bool, uf_emitente: str, ligada: bool) -> str:
    """
    O que falta para a venda a empresa com IE de outro estado sair pela regra.

    Só orienta: quem liga a opção é a loja, com o contador. Fora do CE ou do
    Simples a regra não existe, e a dica é vazia.
    """
    if not simples_nacional or (uf_emitente or "").upper() != "CE":
        return ""
    faltas = []
    if not item_com_st_recolhida(fiscal, simples_nacional):
        cfop = getattr(fiscal, "cfop_padrao", None) or "vazio"
        csosn = getattr(fiscal, "csosn", None) or "vazio"
        faltas.append(
            f"no cadastro do produto, CFOP {CFOP_INTERNO_ST_RECOLHIDA} e CSOSN {CSOSN_ST_RECOLHIDA} "
            f"(hoje: CFOP {cfop} e CSOSN {csosn})"
        )
    if not ligada:
        faltas.append(f"ligar a opção 'Fabricante no Ceará com ICMS-ST pago em DAE' em {CAMINHO_DA_OPCAO}")
    if not faltas:
        return ""
    return (
        " Se a loja fabrica o produto e o contador orientou 6401 com CSOSN 500, o perfil "
        f"não é necessário. Falta: {'; e '.join(faltas)}."
    )
