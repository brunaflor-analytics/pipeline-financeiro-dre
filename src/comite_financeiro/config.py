"""Configuração externa e segredos exclusivamente por variável de ambiente.

Nenhum caminho, endereço ou credencial real vive no código. A simulação
funciona sem nenhuma variável definida; o envio opcional do payload só
acontece se as variáveis de ambiente correspondentes existirem.
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path


def configurar_logging(nivel: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, nivel.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


@dataclass(frozen=True)
class Config:
    unidades: tuple[str, ...] = ("Unidade Alfa", "Unidade Beta", "Unidade Gama")
    canais_venda_direta: tuple[str, ...] = ("Venda Direta",)
    pasta_saida: Path = Path("exemplos_saida")
    # Segredos: lidos do ambiente, nunca de arquivo versionado.
    sync_url: str | None = field(default=None, repr=False)
    sync_api_key: str | None = field(default=None, repr=False)
    usuario_coleta: str | None = field(default=None, repr=False)
    senha_coleta: str | None = field(default=None, repr=False)

    @classmethod
    def carregar(cls, caminho: str | Path | None = None) -> "Config":
        dados: dict = {}
        if caminho is not None:
            p = Path(caminho)
            if not p.exists():
                raise FileNotFoundError(f"Arquivo de configuração não encontrado: {p}")
            dados = json.loads(p.read_text(encoding="utf-8"))
        return cls(
            unidades=tuple(dados.get("unidades", cls.unidades)),
            canais_venda_direta=tuple(
                dados.get("canais_venda_direta", cls.canais_venda_direta)
            ),
            pasta_saida=Path(dados.get("pasta_saida", "exemplos_saida")),
            sync_url=os.environ.get("COMITE_SYNC_URL") or None,
            sync_api_key=os.environ.get("COMITE_SYNC_API_KEY") or None,
            usuario_coleta=os.environ.get("COMITE_USUARIO") or None,
            senha_coleta=os.environ.get("COMITE_SENHA") or None,
        )

    def exigir_credenciais_coleta(self) -> None:
        if not self.usuario_coleta or not self.senha_coleta:
            raise RuntimeError(
                "Defina COMITE_USUARIO e COMITE_SENHA no ambiente para coletar dados."
            )
