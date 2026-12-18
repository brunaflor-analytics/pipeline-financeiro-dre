"""Testes das regras de cálculo, todos com valores fictícios."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from comite_financeiro.dfc import Lancamento, classificar_lancamento, consolidar_dfc
from comite_financeiro.dre import (
    LinhaDRE,
    extrair_codigo_conta,
    grupo_da_conta,
    normalizar_sinal,
    resumir_dre,
)
from comite_financeiro.etl import enviar_payload, montar_payload
from comite_financeiro.config import Config
from comite_financeiro.meios_pagamento import derivar_lojas, resumir_meios
from comite_financeiro.planilha import atualizar_por_codigo


class TestDRE(unittest.TestCase):
    def test_extrair_codigo(self):
        self.assertEqual(extrair_codigo_conta("3.1 Custo da mercadoria"), "3.1")
        self.assertIsNone(extrair_codigo_conta("Sem código"))

    def test_grupo_e_sinal(self):
        self.assertEqual(grupo_da_conta("1.1"), "receita_bruta")
        self.assertEqual(normalizar_sinal("2.1", 1200), -1200)   # dedução vira negativa
        self.assertEqual(normalizar_sinal("2.1", -1200), -1200)  # sem duplicar o sinal
        self.assertEqual(normalizar_sinal("1.1", 5000), 5000)
        with self.assertRaises(ValueError):
            grupo_da_conta("9.9")

    def test_resumo_e_variacao(self):
        linhas = [
            LinhaDRE("Unidade Alfa", "2026-01", "1.1", "Vendas", 100000, 95000),
            LinhaDRE("Unidade Alfa", "2026-01", "2.1", "Impostos", 12000, 11400),
            LinhaDRE("Unidade Alfa", "2026-01", "3.1", "CMV", 52000, 50000),
            LinhaDRE("Unidade Alfa", "2026-01", "5.1", "Folha", 15000, 15000),
            LinhaDRE("Unidade Alfa", "2026-01", "6.1", "Aluguel", 8000, 8000),
        ]
        resumo = resumir_dre(linhas)
        self.assertEqual(resumo["real"]["receita_liquida"], 88000)
        self.assertEqual(resumo["real"]["margem_contribuicao_1"], 36000)
        self.assertEqual(resumo["real"]["ebitda"], 13000)
        self.assertEqual(resumo["variacao"]["receita_bruta"]["diferenca"], 5000)
        self.assertAlmostEqual(
            resumo["variacao"]["receita_bruta"]["pct_sobre_orcado"], 5.26, places=2
        )

    def test_variacao_sem_orcado_eh_none(self):
        linhas = [LinhaDRE("Unidade Alfa", "2026-01", "7.1", "Outros", -1000, 0)]
        self.assertIsNone(resumir_dre(linhas)["variacao"]["outros_resultados"]["pct_sobre_orcado"])


class TestDFC(unittest.TestCase):
    def test_classificacao(self):
        self.assertEqual(classificar_lancamento("Recebimento cartão vendas")[0], "operacional")
        self.assertEqual(classificar_lancamento("Transferência entre contas próprias")[0], "transferencia")
        self.assertEqual(classificar_lancamento("Amortização de financiamento")[0], "financiamento")
        self.assertEqual(classificar_lancamento("Algo desconhecido")[0], "nao_classificado")

    def test_consolidacao_ignora_transferencia_interna(self):
        lancamentos = [
            Lancamento("2026-01-05", "Recebimento cartao vendas", 80000),
            Lancamento("2026-01-08", "Pagamento fornecedor", -45000),
            Lancamento("2026-01-18", "Transferencia entre contas proprias", 10000),
            Lancamento("2026-01-28", "Lancamento generico", -650),
        ]
        dfc = consolidar_dfc(lancamentos, saldo_inicial=50000)
        self.assertEqual(dfc["entradas"], 80000)
        self.assertEqual(dfc["saidas"], -45650)
        self.assertEqual(dfc["saldo_final"], 84350)
        self.assertEqual(dfc["nao_classificados"], 1)


class TestMeiosPagamento(unittest.TestCase):
    def test_deriva_lojas_por_diferenca(self):
        lojas = derivar_lojas({"Pix": 40000, "Boleto": 10000}, {"Pix": 15000, "Boleto": 10000})
        self.assertEqual(lojas, {"Pix": 25000, "Boleto": 0})

    def test_diferenca_negativa_eh_erro(self):
        with self.assertRaises(ValueError):
            derivar_lojas({"Pix": 10000}, {"Pix": 15000})

    def test_participacao_soma_cem(self):
        resumo = resumir_meios({"Pix": 60000, "Dinheiro": 40000}, {"Pix": 10000, "Dinheiro": 0})
        self.assertAlmostEqual(sum(resumo["participacao_pct"].values()), 100.0)


class TestPlanilhaEETL(unittest.TestCase):
    def test_atualiza_por_codigo_e_reporta_sem_linha(self):
        planilha = {"1.1 Vendas": {}, "3.1 CMV": {}}
        resultado = atualizar_por_codigo(
            planilha, {"1.1 Vendas de mercadorias": 100000, "9.9 Conta nova": 10}, "2026-01"
        )
        self.assertEqual(planilha["1.1 Vendas"]["2026-01"], 100000)
        self.assertEqual(resultado["sem_linha"], ["9.9 Conta nova"])

    def test_payload_com_checksum_e_dry_run(self):
        payload = montar_payload("2026-01", {"Unidade Alfa": {}}, {}, {})
        self.assertEqual(len(payload["checksum_sha256"]), 64)
        self.assertEqual(enviar_payload(payload, Config()), "dry-run")


if __name__ == "__main__":
    unittest.main()
