"""Inspect the unspent outputs of a P2SH address on Testnet4."""

import json
import re
from dataclasses import dataclass
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import urlopen

from common.network import get_network_config
from common.utxo import UTXO, UTXOProviderError, fetch_utxos


@dataclass(frozen=True)
class FundingOutput:
    utxo: UTXO
    block_height: int | None
    confirmations: int


def _get_text(url: str) -> str:
    try:
        with urlopen(url, timeout=10) as response:
            return response.read().decode("utf-8").strip()
    except HTTPError as exc:
        with exc:
            raise UTXOProviderError(f"Explorer returned HTTP {exc.code} for {url}.") from exc
    except (OSError, UnicodeError, HTTPException) as exc:
        raise UTXOProviderError(f"Could not read the explorer response for {url}: {exc}") from exc


def _get_transaction(base_url: str, txid: str) -> tuple[list, int | None]:
    try:
        transaction = json.loads(_get_text(f"{base_url}/tx/{txid}"))
    except json.JSONDecodeError as exc:
        raise UTXOProviderError(f"Explorer returned invalid JSON for funding TXID {txid}.") from exc
    if not isinstance(transaction, dict) or transaction.get("txid") != txid:
        raise UTXOProviderError(f"Explorer did not return the requested funding TXID {txid}.")

    outputs = transaction.get("vout")
    status = transaction.get("status")
    if not isinstance(outputs, list) or not isinstance(status, dict) or type(status.get("confirmed")) is not bool:
        raise UTXOProviderError(f"Explorer returned invalid outputs or status for funding TXID {txid}.")
    if not status["confirmed"]:
        return outputs, None
    height = status.get("block_height")
    if type(height) is not int or height < 0:
        raise UTXOProviderError(f"Explorer returned an invalid block height for funding TXID {txid}.")
    return outputs, height


def inspect_funding(
    address: str, script_pubkey_hex: str, funding_txid: str | None = None
) -> list[FundingOutput]:
    """Cross-check each UTXO with its funding transaction and count confirmations."""
    if funding_txid is not None and not re.fullmatch(r"[0-9a-fA-F]{64}", funding_txid):
        raise ValueError("Funding TXID must contain exactly 64 hexadecimal characters.")
    network = get_network_config()
    utxos = fetch_utxos(address, network=network)
    if funding_txid is not None:
        funding_txid = funding_txid.lower()
        utxos = [utxo for utxo in utxos if utxo.txid == funding_txid]
        if not utxos:
            raise UTXOProviderError(f"No unspent output from funding TXID {funding_txid} at {address}.")

    base_url = network.explorer_api_base_url
    transactions = {
        txid: _get_transaction(base_url, txid) for txid in dict.fromkeys(utxo.txid for utxo in utxos)
    }
    tip = None
    results = []
    for utxo in utxos:
        outputs, height = transactions[utxo.txid]
        output = outputs[utxo.vout] if utxo.vout < len(outputs) else None
        if (
            not isinstance(output, dict)
            or output.get("scriptpubkey") != script_pubkey_hex
            or type(output.get("value")) is not int
            or output.get("value") != utxo.value_sat
        ):
            raise UTXOProviderError(f"Funding output {utxo.txid}:{utxo.vout} does not match the P2SH script or UTXO value.")

        confirmations = 0
        if height is not None:
            if tip is None:
                tip_text = _get_text(f"{base_url}/blocks/tip/height")
                if not re.fullmatch(r"[0-9]+", tip_text):
                    raise UTXOProviderError("Explorer returned an invalid chain tip height.")
                tip = int(tip_text)
            if tip < height:
                raise UTXOProviderError("Explorer tip precedes the funding block. Query again for current data.")
            confirmations = tip - height + 1
        results.append(FundingOutput(utxo, height, confirmations))
    return results
