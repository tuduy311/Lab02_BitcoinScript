"""Broadcast a locally signed 2-of-2 spend through the Testnet4 explorer."""

import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from bitcoin.core import CheckTransaction, CTransaction, ValidationError, b2lx
from bitcoin.core.serialize import SerializationError

from common.network import get_network_config
from task2_multisig.spend_multisig import funding_output, verify_spend


class ExplorerError(RuntimeError):
    """The explorer did not return the expected data."""


@dataclass(frozen=True)
class BroadcastResult:
    funding_txid: str
    funding_vout: int
    txid: str
    confirmed: bool | None
    status_error: str | None = None


def _request_text(url: str, raw_hex: str | None = None) -> str:
    data = None if raw_hex is None else raw_hex.encode("ascii")
    headers = {} if data is None else {"Content-Type": "text/plain"}
    request = Request(url, data=data, headers=headers)
    try:
        with urlopen(request, timeout=10) as response:
            return response.read().decode("utf-8").strip()
    except HTTPError as exc:
        with exc:
            reason = exc.read(256).decode("utf-8", errors="replace").strip()
        raise ExplorerError(f"Explorer HTTP {exc.code} at {url}: {reason or exc.reason}") from exc
    except (URLError, OSError, UnicodeError) as exc:
        raise ExplorerError(f"Could not read the explorer response for {url}: {exc}") from exc


def _read_status(url: str, field: str) -> dict:
    try:
        status = json.loads(_request_text(url))
    except json.JSONDecodeError as exc:
        raise ExplorerError(f"Explorer returned invalid JSON for {url}.") from exc
    if not isinstance(status, dict) or type(status.get(field)) is not bool:
        raise ExplorerError(f"Explorer response for {url} is missing the Boolean {field!r} field.")
    return status


def broadcast_spend(tx: CTransaction) -> BroadcastResult:
    """Check the funding output on Testnet4, submit once, and read spend status."""
    base_url = get_network_config().explorer_api_base_url
    CheckTransaction(tx)
    if len(tx.vin) != 1 or tx.has_witness():
        raise ValueError("Expected one legacy P2SH input.")

    prevout = tx.vin[0].prevout
    funding_txid = b2lx(prevout.hash)
    txid = b2lx(tx.GetTxid())
    funding_url = f"{base_url}/tx/{funding_txid}"
    funding_hex = _request_text(f"{funding_url}/hex")
    try:
        funding_tx = CTransaction.deserialize(bytes.fromhex(funding_hex))
    except (SerializationError, ValueError) as exc:
        raise ExplorerError("Explorer returned invalid funding transaction hex.") from exc

    verify_spend(tx, funding_output(funding_tx, funding_txid, prevout.n))
    outspend = _read_status(f"{funding_url}/outspend/{prevout.n}", "spent")
    if outspend["spent"]:
        if outspend.get("txid") != txid:
            raise ExplorerError("The funding output has already been spent by another transaction.")
    else:
        try:
            announced_txid = _request_text(f"{base_url}/tx", tx.serialize().hex())
        except ExplorerError as exc:
            raise ExplorerError(f"Broadcast did not return a TXID. Check {txid} before retrying. {exc}") from exc
        if announced_txid.lower() != txid:
            raise ExplorerError(f"Explorer returned an unexpected TXID. Check {txid} before retrying.")

    try:
        status = _read_status(f"{base_url}/tx/{txid}/status", "confirmed")
    except ExplorerError as exc:
        return BroadcastResult(funding_txid, prevout.n, txid, None, str(exc))
    return BroadcastResult(funding_txid, prevout.n, txid, status["confirmed"])


def main() -> None:
    parser = argparse.ArgumentParser(description="Broadcast a signed 2-of-2 P2SH spend on Testnet4.")
    parser.add_argument("--signed-tx-file", type=Path, required=True)
    args = parser.parse_args()
    try:
        tx = CTransaction.deserialize(bytes.fromhex(args.signed_tx_file.read_text(encoding="ascii")))
        result = broadcast_spend(tx)
    except (OSError, SerializationError, ValidationError, ValueError, ExplorerError) as exc:
        parser.error(str(exc))

    base_url = get_network_config().explorer_api_base_url.removesuffix("/api")
    print(f"Funding UTXO: {result.funding_txid}:{result.funding_vout}")
    print(f"Funding explorer: {base_url}/tx/{result.funding_txid}")
    print(f"Spend TXID: {result.txid}")
    print(f"Spend explorer: {base_url}/tx/{result.txid}")
    if result.confirmed is None:
        print(f"Explorer confirmation status unavailable. {result.status_error}")
    else:
        print("Explorer status: confirmed" if result.confirmed else "Explorer status: seen, unconfirmed")


if __name__ == "__main__":
    main()
