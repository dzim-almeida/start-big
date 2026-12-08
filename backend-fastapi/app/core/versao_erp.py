# ---------------------------------------------------------------------------
# ARQUIVO: app/core/versao_erp.py
# DESCRICAO: Versao do ERP. E o UNICO lugar onde ela e escrita no codigo.
#            Vai no cabecalho X-ERP-Versao de toda chamada a API da plataforma.
# ---------------------------------------------------------------------------

# Formato obrigatorio: MAIOR.MENOR.CORRECAO (ex.: "2.14.0").
# Sem "v" na frente e sem sufixo (-beta).
#
# ATENCAO: "0.0.0" e um PLACEHOLDER. O numero oficial ainda nao foi definido.
# Troque aqui pelo numero confirmado (o mesmo que aparece na tela "Sobre").
# Nao use outro lugar para guardar a versao: so esta linha.
VERSAO_DO_ERP = "0.0.0"
