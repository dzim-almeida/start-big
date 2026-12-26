# ---------------------------------------------------------------------------
# ARQUIVO: app/db/models/empresa_fiscal_settings.py
# DESCRIÇÃO: Modelo SQLAlchemy para a tabela 'empresa_fiscal_settings'.
#            Armazena configurações fiscais da empresa (NFe, NFCe, NFSe, certificados).
# ---------------------------------------------------------------------------

from datetime import datetime
from typing import Optional, TYPE_CHECKING
from sqlalchemy import Boolean, Integer, String, DateTime, ForeignKey, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.empresa import Empresa


class EmpresaFiscalSettings(Base):
    """
    Configurações fiscais da empresa para emissão de documentos eletrônicos.
    Relacionamento 1:1 com Empresa.

    A senha do certificado A1 (`certificado_senha`) É persistida, criptografada
    com Fernet — a emissão precisa dela a cada chamada. A docstring anterior
    afirmava o contrário e contradizia o próprio modelo.
    """
    __tablename__ = "empresa_fiscal_settings"

    # --- Identificação ---
    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
        doc="ID único das configurações fiscais"
    )
    empresa_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("empresas.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        doc="ID da empresa (FK única - relacionamento 1:1)"
    )

    # --- Ambiente de Emissão ---
    ambiente_emissao: Mapped[int] = mapped_column(
        Integer,
        default=2,
        nullable=False,
        doc="Ambiente: 1=Produção, 2=Homologação (Testes)"
    )

    # --- NFe (Modelo 55) ---
    serie_nfe: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
        doc="Série da NFe"
    )
    ultimo_numero_nfe: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Último número de NFe emitida"
    )

    # --- NFCe (Modelo 65) ---
    serie_nfce: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False,
        doc="Série da NFCe"
    )
    ultimo_numero_nfce: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Último número de NFCe emitida"
    )

    # Piso da numeração da NF-e: o último número informado À MÃO (configuração
    # ou ajuste depois de uma Rejeição 539). Abaixo dele, número sem nota é do
    # sistema anterior, não buraco — a SEFAZ recusa inutilizar número usado.
    # 0 = a regra de sempre. Ver `services/fiscal/numeracao.py`.
    numeracao_piso_nfe: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
        doc="Último número NF-e informado à mão; abaixo dele a sequência é do sistema anterior",
    )

    # Trava contra a Rejeição 204 (duplicidade). Uma loja que vem de outro ERP
    # entra com "último número 0" por padrão e emitiria a nota 1 de novo. Fica
    # False até alguém confirmar série e último número na tela de Emissão
    # Estadual; até lá `verificar_emitente` barra qualquer emissão.
    # `server_default="0"` e não "false": o SQLite guarda Boolean como inteiro.
    numeracao_confirmada: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("0"),
        nullable=False,
        doc="Operador/implantador confirmou formalmente a série e o último número emitido",
    )

    # Fabricante do CE com ICMS-ST recolhido em DAE (Decreto 32.900/2018). Ver
    # `services/fiscal/derivacao/st_fabricante_ce.py`. Nasce desligada.
    nfe_st_fabricante_ce: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("0"),
        nullable=False,
        doc="Item 5401/6401 + CSOSN 500 sai sem valor de ST na nota; o imposto vai em DAE",
    )

    # pCredSN da loja (CSOSN 101/201): o percentual de ICMS da faixa do Simples
    # que o comprador pode creditar — informado pelo contador, muda com a
    # faixa de faturamento. NÃO é a alíquota do ICMS do produto (18%): usar
    # aquela transferia crédito que não existe. O produto pode ter o seu (campo
    # `aliquota_icms` na tributação dele); sem nenhum dos dois a nota é
    # barrada. Ver `services/fiscal/derivacao/credito_simples.py`.
    nfe_aliquota_credito_simples: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        doc="Alíquota de crédito do Simples (pCredSN) em centésimos de ponto: 256 = 2,56%",
    )

    # --- CSC (Código de Segurança do Contribuinte - NFCe) ---
    csc_token: Mapped[Optional[str]] = mapped_column(
        String(300),
        nullable=True,
        doc=(
            "Token CSC para NFCe, CRIPTOGRAFADO com Fernet. O CSC em si tem "
            "poucas dezenas de caracteres, mas o texto cifrado passa de 180 — "
            "daí o campo ser bem maior que o segredo que guarda."
        )
    )
    csc_id: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True,
        doc="ID do Token CSC (ex: 000001)"
    )
    limite_consumidor_anonimo: Mapped[int] = mapped_column(
        Integer,
        default=1000000,
        nullable=False,
        doc=(
            "Teto em CENTAVOS para emitir NFC-e sem identificar o comprador. "
            "Acima dele a SEFAZ exige CPF/CNPJ no cupom. Configurável porque a "
            "faixa é estadual (na maioria das UFs R$ 10.000,00 = 1000000) e "
            "muda por legislação — fixar em código exigiria um instalador novo "
            "a cada mudança de estado."
        )
    )

    # --- NFSe (Serviços / RPS) ---
    rps_serie: Mapped[Optional[str]] = mapped_column(
        String(10),
        nullable=True,
        doc="Série do RPS para NFSe"
    )
    rps_ultimo_numero: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False,
        doc="Último número de RPS emitido"
    )

    # --- Integração Municipal (Prefeitura) ---
    prefeitura_login: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Login de acesso ao portal da prefeitura"
    )
    prefeitura_senha: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Senha do portal da prefeitura (criptografada)"
    )
    prefeitura_token_api: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
        doc="Token/Chave de API da prefeitura (webservice)"
    )
    regime_tributacao_iss: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        doc="Regime de tributação ISS: 1-Microempresa Municipal, 2-Estimativa, 3-Sociedade de Profissionais, 4-Cooperativa, 5-MEI, 6-ME/EPP Simples Nacional"
    )

    # --- NFS-e: as decisões do contador como opção (docs/nfse-fase2-plano.md, G3) ---
    # Todas nascem no comportamento da fase 1: desligadas / vazias.
    nfse_reter_iss_pj: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="0", nullable=False,
        doc="Tomador PJ retém o ISS (tpRetISSQN 2). Desligado: ISS não retido.",
    )
    nfse_uma_nota_por_codigo: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="0", nullable=False,
        doc="OS com serviços de códigos nacionais diferentes vira uma NFS-e por código "
            "(desligado: é pendência).",
    )
    nfse_ibs_cbs_cst: Mapped[Optional[str]] = mapped_column(
        String(3), nullable=True,
        doc="CST IBS/CBS padrão para o serviço que não tem o seu.",
    )
    nfse_ibs_cbs_cclass: Mapped[Optional[str]] = mapped_column(
        String(6), nullable=True,
        doc="cClassTrib IBS/CBS padrão para o serviço que não tem o seu.",
    )
    nfse_ibs_cbs_cind_op: Mapped[Optional[str]] = mapped_column(
        String(6), nullable=True,
        doc="cIndOp padrão (indicador da operação, 6 dígitos). Obrigatório com CST 000 "
            "(E0860 da Sefin, também para MEI). 050101 = no estabelecimento; 050102 = em outro local.",
    )
    # Padrão fiscal da loja para serviços NOVOS (M2 de docs/nfse-melhorias-
    # plano.md): o cadastro já nasce com eles. Não vale para a emissão --
    # serviço sem código continua pendência; o padrão só poupa digitação.
    nfse_padrao_codigo_nacional: Mapped[Optional[str]] = mapped_column(
        String(6), nullable=True, doc="Código de tributação nacional sugerido para serviços novos.",
    )
    nfse_padrao_nbs: Mapped[Optional[str]] = mapped_column(
        String(9), nullable=True, doc="NBS sugerido para serviços novos.",
    )
    nfse_padrao_aliquota_iss: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True, doc="Alíquota de ISS sugerida (centésimos de ponto: 500 = 5%).",
    )

    # --- Certificado Digital ---
    tipo_certificado: Mapped[str] = mapped_column(
        String(10),
        default="ARQUIVO",
        nullable=False,
        doc="Tipo: ARQUIVO (A1), WINDOWS (Store do SO), NENHUM"
    )
    certificado_digital_path: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
        doc="Caminho do arquivo .pfx/.p12 (certificado A1)"
    )
    certificado_validade: Mapped[Optional[datetime]] = mapped_column(
        DateTime,
        nullable=True,
        doc="Data de validade do certificado digital"
    )
    certificado_subject: Mapped[Optional[str]] = mapped_column(
        String(300),
        nullable=True,
        doc="Subject/CN do certificado (nome da empresa no certificado)"
    )
    certificado_thumbprint: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Thumbprint do certificado Windows (identificador único)"
    )
    certificado_senha: Mapped[Optional[str]] = mapped_column(
        String(200),
        nullable=True,
        doc="Senha do certificado digital A1 (Criptografada com Fernet)"
    )
    certificado_status: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Status da conexão do certificado. Ex: CONECTADO_NUVEM, ERRO, etc."
    )
    certificado_cnpj: Mapped[Optional[str]] = mapped_column(
        String(14),
        nullable=True,
        doc="CNPJ extraído do certificado (somente números)"
    )

    # --- Metadados ---
    data_criacao: Mapped[datetime] = mapped_column(
        DateTime,
        default=func.now(),
        nullable=False,
        doc="Data de criação do registro"
    )
    data_atualizacao: Mapped[datetime] = mapped_column(
        DateTime,
        default=func.now(),
        onupdate=func.now(),
        nullable=False,
        doc="Data da última atualização"
    )

    # --- Relacionamento ---
    empresa: Mapped["Empresa"] = relationship(
        "Empresa",
        back_populates="fiscal_settings",
        doc="Empresa proprietária destas configurações"
    )

    def __repr__(self) -> str:
        return f"<EmpresaFiscalSettings(id={self.id}, empresa_id={self.empresa_id}, ambiente={self.ambiente_emissao})>"
