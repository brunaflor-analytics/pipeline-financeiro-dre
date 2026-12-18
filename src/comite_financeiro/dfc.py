"""Classificação de lançamentos de extrato e consolidação do fluxo de caixa (DFC).

Cada lançamento é classificado por regras de palavras-chave em um pilar
(operacional, investimento, financiamento) e uma categoria. Transferências
entre contas próprias são marcadas à parte para não inflar entradas/saídas,
e o que não casa com nenhuma regra cai em 'nao_classificado' — visível no
resumo, nunca descartado em silêncio.
"""

from __future__ import annotations

import logging
import unicodedata
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# (palavras-chave, pilar, categoria) — avaliadas em ordem.
REGRAS: tuple[tuple[tuple[str, ...], str, str], ...] = (
    (("transferencia entre contas", "transferencia interna"), "transferencia", "transferencia_interna"),
    (("recebimento cartao", "venda", "recebimento cliente"), "operacional", "recebimentos_vendas"),
    (("fornecedor", "compra mercadoria"), "operacional", "fornecedores"),
    (("folha", "salario", "encargos"), "operacional", "pessoal"),
    (("aluguel", "condominio", "energia", "internet"), "operacional", "estrutura"),
    (("imposto", "taxa", "tributo"), "operacional", "impostos_taxas"),
    (("equipamento", "reforma", "investimento"), "investimento", "capex"),
    (("emprestimo", "financiamento", "amortizacao"), "financiamento", "divida"),
    (("tarifa bancaria", "juros"), "operacional", "despesas_financeiras"),
)


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", texto or "")
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(sem_acento.lower().split())


@dataclass(frozen=True)
class Lancamento:
    data: str  # AAAA-MM-DD
    descricao: str
    valor: float  # positivo = entrada, negativo = saída
    conta: str = "Conta fictícia"


def classificar_lancamento(descricao: str) -> tuple[str, str]:
    texto = _normalizar(descricao)
    for chaves, pilar, categoria in REGRAS:
        if any(chave in texto for chave in chaves):
            return pilar, categoria
    return "nao_classificado", "nao_classificado"


def consolidar_dfc(lancamentos: list[Lancamento], saldo_inicial: float = 0.0) -> dict:
    pilares: dict[str, dict[str, float]] = {}
    categorias: dict[str, float] = {}
    entradas = saidas = 0.0
    nao_classificados = 0
    for lanc in lancamentos:
        pilar, categoria = classificar_lancamento(lanc.descricao)
        if pilar == "transferencia":
            continue  # movimento interno: não é geração nem consumo de caixa
        if pilar == "nao_classificado":
            nao_classificados += 1
        bloco = pilares.setdefault(pilar, {"entradas": 0.0, "saidas": 0.0, "liquido": 0.0})
        if lanc.valor >= 0:
            bloco["entradas"] += lanc.valor
            entradas += lanc.valor
        else:
            bloco["saidas"] += lanc.valor
            saidas += lanc.valor
        bloco["liquido"] += lanc.valor
        categorias[categoria] = categorias.get(categoria, 0.0) + lanc.valor

    if nao_classificados:
        logger.warning("%d lançamento(s) sem classificação", nao_classificados)
    variacao = entradas + saidas
    return {
        "saldo_inicial": round(saldo_inicial, 2),
        "entradas": round(entradas, 2),
        "saidas": round(saidas, 2),
        "variacao_caixa": round(variacao, 2),
        "saldo_final": round(saldo_inicial + variacao, 2),
        "por_pilar": {
            p: {k: round(v, 2) for k, v in bloco.items()} for p, bloco in sorted(pilares.items())
        },
        "por_categoria": {c: round(v, 2) for c, v in sorted(categorias.items())},
        "nao_classificados": nao_classificados,
    }
