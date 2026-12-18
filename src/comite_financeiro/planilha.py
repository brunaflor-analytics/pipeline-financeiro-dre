"""Atualização de planilha de acompanhamento por código de conta.

No processo real, a planilha de acompanhamento (com fórmulas e gráficos) é
atualizada escrevendo apenas as células de valor, localizadas pelo código
da conta — nunca pela posição fixa da linha. Aqui a mesma regra roda sobre
uma estrutura em memória, para a simulação não depender de Excel.
"""

from __future__ import annotations

import logging

from .dre import extrair_codigo_conta, normalizar_sinal

logger = logging.getLogger(__name__)


def atualizar_por_codigo(
    planilha: dict[str, dict[str, float]],
    valores_por_rotulo: dict[str, float],
    mes_ref: str,
) -> dict:
    """Escreve valores do mês nas linhas da planilha, casando pelo código.

    `planilha` mapeia rótulo da linha -> {mes_ref: valor}. Rótulos sem
    código ou códigos sem linha correspondente são reportados, não ignorados.
    """
    linhas_por_codigo: dict[str, str] = {}
    for rotulo in planilha:
        codigo = extrair_codigo_conta(rotulo)
        if codigo:
            linhas_por_codigo[codigo] = rotulo

    atualizadas, sem_linha = [], []
    for rotulo_origem, valor in valores_por_rotulo.items():
        codigo = extrair_codigo_conta(rotulo_origem)
        if codigo is None or codigo not in linhas_por_codigo:
            sem_linha.append(rotulo_origem)
            continue
        planilha[linhas_por_codigo[codigo]][mes_ref] = round(
            normalizar_sinal(codigo, valor), 2
        )
        atualizadas.append(codigo)
    if sem_linha:
        logger.warning("%d conta(s) sem linha na planilha: %s", len(sem_linha), sem_linha)
    return {"atualizadas": sorted(atualizadas), "sem_linha": sem_linha}
