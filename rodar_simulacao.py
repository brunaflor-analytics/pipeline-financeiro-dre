#!/usr/bin/env python3
"""Roda a simulação completa com dados 100% sintéticos.

Uso:
    python3 rodar_simulacao.py [--config config.example.json]

Gera exemplos_saida/resumo_sintetico.json e exemplos_saida/resumo_sintetico.md,
ambos marcados como fictícios. Não acessa rede nem nenhuma fonte real.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from comite_financeiro.config import Config, configurar_logging
from comite_financeiro.dfc import Lancamento, consolidar_dfc
from comite_financeiro.dre import LinhaDRE, resumir_dre
from comite_financeiro.etl import enviar_payload, montar_payload
from comite_financeiro.meios_pagamento import resumir_meios
from comite_financeiro.planilha import atualizar_por_codigo

logger = logging.getLogger("simulacao")
RAIZ = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=None, help="JSON de configuração (opcional)")
    args = parser.parse_args()
    configurar_logging()

    try:
        config = Config.carregar(args.config)
        dados = json.loads((RAIZ / "examples" / "dados_sinteticos.json").read_text(encoding="utf-8"))
        mes_ref = dados["mes_ref"]

        linhas = [LinhaDRE(mes_ref=mes_ref, **item) for item in dados["dre"]]
        dre_por_unidade = {
            unidade: resumir_dre([l for l in linhas if l.unidade == unidade])
            for unidade in sorted({l.unidade for l in linhas})
        }
        dre_consolidada = resumir_dre(linhas)

        dfc = consolidar_dfc(
            [Lancamento(**item) for item in dados["dfc"]["lancamentos"]],
            saldo_inicial=dados["dfc"]["saldo_inicial"],
        )
        meios = resumir_meios(
            dados["meios_pagamento"]["consolidado"],
            dados["meios_pagamento"]["venda_direta"],
        )

        # Demonstra a atualização da planilha de acompanhamento por código.
        planilha = {
            "1.1 Vendas de mercadorias": {},
            "2.1 Impostos sobre vendas": {},
            "3.1 Custo da mercadoria vendida": {},
            "5.1 Folha e encargos": {},
        }
        alfa = {f"{l.codigo} {l.nome}": l.valor_real for l in linhas if l.unidade == "Unidade Alfa"}
        resultado_planilha = atualizar_por_codigo(planilha, alfa, mes_ref)

        payload = montar_payload(mes_ref, dre_por_unidade, dfc, meios)
        status_envio = enviar_payload(payload, config)

        resumo = {
            "_aviso": "SAIDA DE SIMULACAO COM DADOS 100% SINTETICOS E FICTICIOS.",
            "mes_ref": mes_ref,
            "dre_consolidada": dre_consolidada,
            "dre_por_unidade": dre_por_unidade,
            "dfc": dfc,
            "meios_pagamento": meios,
            "planilha_acompanhamento": {"resultado": resultado_planilha, "valores": planilha},
            "payload_checksum_sha256": payload["checksum_sha256"],
            "envio": status_envio,
        }

        pasta_saida = RAIZ / config.pasta_saida
        pasta_saida.mkdir(parents=True, exist_ok=True)
        (pasta_saida / "resumo_sintetico.json").write_text(
            json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (pasta_saida / "resumo_sintetico.md").write_text(
            _markdown(resumo), encoding="utf-8"
        )
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        logger.error("Simulação interrompida: %s", exc)
        return 1

    print("Simulação concluída (dados fictícios).")
    print(f"  DRE consolidada — receita líquida: {dre_consolidada['real']['receita_liquida']:.2f} | "
          f"EBITDA: {dre_consolidada['real']['ebitda']:.2f} | "
          f"lucro líquido: {dre_consolidada['real']['lucro_liquido']:.2f}")
    print(f"  DFC — saldo final fictício: {dfc['saldo_final']:.2f} | "
          f"não classificados: {dfc['nao_classificados']}")
    print(f"  Meios de pagamento — total fictício: {meios['total_consolidado']:.2f}")
    print(f"  Saídas em {pasta_saida}/resumo_sintetico.json e .md | envio: {status_envio}")
    return 0


def _markdown(resumo: dict) -> str:
    real = resumo["dre_consolidada"]["real"]
    dfc = resumo["dfc"]
    meios = resumo["meios_pagamento"]
    linhas = [
        "# Resumo da simulação — dados fictícios",
        "",
        "> Todos os valores abaixo são **sintéticos**, criados só para demonstrar",
        "> as regras de cálculo. Não correspondem a nenhuma empresa real.",
        "",
        f"Mês de referência fictício: `{resumo['mes_ref']}`",
        "",
        "## DRE consolidada (fictícia)",
        "",
        "| Indicador | Valor fictício |",
        "| --- | ---: |",
    ]
    for chave, valor in real.items():
        linhas.append(f"| {chave} | {valor:,.2f} |")
    linhas += [
        "",
        "## Fluxo de caixa (fictício)",
        "",
        f"- Saldo inicial: {dfc['saldo_inicial']:,.2f}",
        f"- Entradas: {dfc['entradas']:,.2f} | Saídas: {dfc['saidas']:,.2f}",
        f"- Saldo final: {dfc['saldo_final']:,.2f}",
        f"- Lançamentos não classificados: {dfc['nao_classificados']}",
        "",
        "## Meios de pagamento (fictícios)",
        "",
        "| Meio | Consolidado | Venda direta | Lojas (derivado) | Participação |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for meio, valor in meios["consolidado"].items():
        linhas.append(
            f"| {meio} | {valor:,.2f} | {meios['venda_direta'][meio]:,.2f} | "
            f"{meios['lojas'][meio]:,.2f} | {meios['participacao_pct'][meio]:.2f}% |"
        )
    linhas.append("")
    return "\n".join(linhas)


if __name__ == "__main__":
    raise SystemExit(main())
