"""Montagem do payload do comitê e envio opcional ao portal.

O payload é um dicionário JSON com metadados, DRE por unidade, DFC e meios
de pagamento. O envio só acontece com URL e chave vindas do ambiente; sem
elas, o pipeline roda em modo de prévia (dry-run) e apenas grava o arquivo.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import urllib.request
from datetime import datetime, timezone

from .config import Config

logger = logging.getLogger(__name__)


def montar_payload(mes_ref: str, dre_por_unidade: dict, dfc: dict, meios: dict) -> dict:
    if not dre_por_unidade:
        raise ValueError("Payload sem nenhuma unidade de DRE.")
    payload = {
        "mes_ref": mes_ref,
        "gerado_em": datetime.now(timezone.utc).isoformat(),
        "origem": "simulacao_dados_sinteticos",
        "dre_por_unidade": dre_por_unidade,
        "dfc": dfc,
        "meios_pagamento": meios,
    }
    bruto = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    payload["checksum_sha256"] = hashlib.sha256(bruto).hexdigest()
    return payload


def enviar_payload(payload: dict, config: Config, timeout: int = 30) -> str:
    """Envia o payload compactado; retorna 'dry-run' se não houver destino."""
    if not config.sync_url or not config.sync_api_key:
        logger.info("Sem destino configurado no ambiente: envio em dry-run.")
        return "dry-run"
    corpo = gzip.compress(json.dumps(payload, ensure_ascii=False).encode("utf-8"))
    requisicao = urllib.request.Request(
        config.sync_url,
        data=corpo,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Content-Encoding": "gzip",
            "Authorization": f"Bearer {config.sync_api_key}",
        },
    )
    try:
        with urllib.request.urlopen(requisicao, timeout=timeout) as resposta:
            logger.info("Payload enviado, status %s", resposta.status)
            return f"enviado:{resposta.status}"
    except OSError as exc:  # rede, DNS, HTTP — sem vazar a chave no log
        raise RuntimeError(f"Falha ao enviar payload: {exc.__class__.__name__}") from exc
