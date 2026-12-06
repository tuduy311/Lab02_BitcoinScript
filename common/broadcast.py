import logging
import re
import urllib.error
import urllib.request
from pathlib import Path

from common.network import NetworkConfig, get_network_config


logger = logging.getLogger(__name__)


class BroadcastError(RuntimeError):
    """Raised when the explorer cannot broadcast a transaction."""


def save_broadcast_txid(txid: str, destination: Path) -> None:
    if not re.fullmatch(r"[0-9a-fA-F]{64}", txid):
        raise ValueError("Transaction ID must contain exactly 64 hexadecimal characters.")
    try:
        with destination.open("a", encoding="ascii") as record:
            record.write(f"{txid.lower()}\n")
    except OSError as exc:
        raise BroadcastError(
            f"Broadcast succeeded with TXID {txid.lower()}, but it could not be "
            f"saved to {destination}: {exc}"
        ) from exc


def broadcast_transaction(
    raw_tx_hex: str,
    network: NetworkConfig | None = None,
    timeout: float = 10.0,
) -> str:
    if not isinstance(raw_tx_hex, str) or not re.fullmatch(
        r"(?:[0-9a-fA-F]{2})+", raw_tx_hex
    ):
        raise ValueError("Transaction must be a non-empty hexadecimal string.")
    if timeout <= 0:
        raise ValueError("Timeout must be greater than zero.")

    config = network or get_network_config()
    request = urllib.request.Request(
        config.broadcast_tx_url(),
        data=raw_tx_hex.encode("ascii"),
        headers={
            "Content-Type": "text/plain",
            "User-Agent": "BitcoinScriptLab/0.1",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            txid = response.read().decode("ascii").strip()
    except urllib.error.HTTPError as exc:
        logger.warning("Explorer returned HTTP %s while broadcasting.", exc.code)
        raise BroadcastError(
            f"Explorer returned HTTP {exc.code} while broadcasting the transaction."
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning("Could not broadcast through the explorer: %s", exc)
        raise BroadcastError(
            f"Could not broadcast the transaction through the explorer: {exc}"
        ) from exc
    except UnicodeDecodeError as exc:
        logger.warning("Explorer returned a non-ASCII transaction ID.")
        raise BroadcastError("Explorer returned a non-ASCII transaction ID.") from exc

    if not re.fullmatch(r"[0-9a-fA-F]{64}", txid):
        logger.warning("Explorer returned an invalid transaction ID.")
        raise BroadcastError("Explorer returned an invalid transaction ID.")
    return txid.lower()
