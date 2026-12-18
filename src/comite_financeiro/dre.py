"""Regras de cálculo da DRE (demonstração do resultado).

A ideia central, herdada do processo real, é mapear contas pelo código —
não pela posição da linha na planilha — e normalizar o sinal por grupo:
receita entra positiva; deduções, custos e despesas são apresentados
negativos, mesmo quando a fonte os exporta como valores positivos.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# Grupo contábil pelo primeiro nível do código da conta (plano fictício).
GRUPOS_POR_PREFIXO = {
    "1": "receita_bruta",
    "2": "deducoes",
    "3": "cmv",
    "4": "despesas_variaveis",
    "5": "pessoal",
    "6": "despesas_fixas",
    "7": "outros_resultados",
}
GRUPOS_NEGATIVOS = {"deducoes", "cmv", "despesas_variaveis", "pessoal", "despesas_fixas"}

_CODIGO_RE = re.compile(r"^\s*(\d+(?:\.\d+)*)\b")


def extrair_codigo_conta(rotulo: str) -> str | None:
    """Extrai o código inicial de um rótulo como '3.1 Custo da mercadoria'."""
    m = _CODIGO_RE.match(rotulo or "")
    return m.group(1) if m else None


def grupo_da_conta(codigo: str) -> str:
    prefixo = (codigo or "").split(".")[0]
    if prefixo not in GRUPOS_POR_PREFIXO:
        raise ValueError(f"Código de conta fora do plano conhecido: {codigo!r}")
    return GRUPOS_POR_PREFIXO[prefixo]


def normalizar_sinal(codigo: str, valor: float) -> float:
    """Aplica a convenção de sinal do grupo, sem duplicar o negativo."""
    grupo = grupo_da_conta(codigo)
    if grupo in GRUPOS_NEGATIVOS:
        return -abs(valor)
    return valor


@dataclass(frozen=True)
class LinhaDRE:
    unidade: str
    mes_ref: str  # AAAA-MM
    codigo: str
    nome: str
    valor_real: float
    valor_orcado: float = 0.0

    @property
    def grupo(self) -> str:
        return grupo_da_conta(self.codigo)


def resumir_dre(linhas: list[LinhaDRE]) -> dict:
    """Consolida linhas (já de uma unidade/mês ou do consolidado) em indicadores."""
    if not linhas:
        raise ValueError("Nenhuma linha de DRE para resumir.")
    totais: dict[str, float] = {g: 0.0 for g in GRUPOS_POR_PREFIXO.values()}
    orcado: dict[str, float] = {g: 0.0 for g in GRUPOS_POR_PREFIXO.values()}
    for linha in linhas:
        totais[linha.grupo] += normalizar_sinal(linha.codigo, linha.valor_real)
        orcado[linha.grupo] += normalizar_sinal(linha.codigo, linha.valor_orcado)

    def indicadores(t: dict[str, float]) -> dict[str, float]:
        receita_liquida = t["receita_bruta"] + t["deducoes"]
        margem1 = receita_liquida + t["cmv"]
        margem2 = margem1 + t["despesas_variaveis"]
        ebitda = margem2 + t["pessoal"] + t["despesas_fixas"]
        return {
            "receita_bruta": round(t["receita_bruta"], 2),
            "deducoes": round(t["deducoes"], 2),
            "receita_liquida": round(receita_liquida, 2),
            "cmv": round(t["cmv"], 2),
            "margem_contribuicao_1": round(margem1, 2),
            "despesas_variaveis": round(t["despesas_variaveis"], 2),
            "margem_contribuicao_2": round(margem2, 2),
            "pessoal": round(t["pessoal"], 2),
            "despesas_fixas": round(t["despesas_fixas"], 2),
            "ebitda": round(ebitda, 2),
            "outros_resultados": round(t["outros_resultados"], 2),
            "lucro_liquido": round(ebitda + t["outros_resultados"], 2),
        }

    real, orc = indicadores(totais), indicadores(orcado)
    variacao = {
        chave: {
            "diferenca": round(real[chave] - orc[chave], 2),
            "pct_sobre_orcado": (
                round((real[chave] - orc[chave]) / abs(orc[chave]) * 100, 2)
                if orc[chave]
                else None
            ),
        }
        for chave in real
    }
    logger.info("DRE resumida: %d linhas", len(linhas))
    return {"real": real, "orcado": orc, "variacao": variacao}
