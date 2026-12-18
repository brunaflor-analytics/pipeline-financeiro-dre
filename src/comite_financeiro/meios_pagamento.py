"""Fechamento por meio de pagamento.

A fonte entrega o consolidado e o recorte de venda direta; o recorte das
lojas físicas é derivado por diferença (consolidado − venda direta), meio a
meio. Diferença negativa indica inconsistência da fonte e é erro, não zero.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def derivar_lojas(consolidado: dict[str, float], venda_direta: dict[str, float]) -> dict[str, float]:
    lojas: dict[str, float] = {}
    for meio, total in consolidado.items():
        diferenca = round(total - venda_direta.get(meio, 0.0), 2)
        if diferenca < 0:
            raise ValueError(
                f"Venda direta maior que o consolidado no meio {meio!r}: fonte inconsistente."
            )
        lojas[meio] = diferenca
    extras = set(venda_direta) - set(consolidado)
    if extras:
        raise ValueError(f"Meios presentes só na venda direta: {sorted(extras)}")
    return lojas


def resumir_meios(consolidado: dict[str, float], venda_direta: dict[str, float]) -> dict:
    lojas = derivar_lojas(consolidado, venda_direta)
    total = round(sum(consolidado.values()), 2)
    if total <= 0:
        raise ValueError("Total consolidado deve ser positivo.")
    participacao = {
        meio: round(valor / total * 100, 2) for meio, valor in sorted(consolidado.items())
    }
    logger.info("Meios de pagamento resumidos: %d meios", len(consolidado))
    return {
        "consolidado": {k: round(v, 2) for k, v in sorted(consolidado.items())},
        "venda_direta": {k: round(v, 2) for k, v in sorted(venda_direta.items())},
        "lojas": dict(sorted(lojas.items())),
        "total_consolidado": total,
        "participacao_pct": participacao,
    }
