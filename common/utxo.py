import json
import logging
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from common.network import NetworkConfig, get_network_config


logger = logging.getLogger(__name__)


class UTXOProviderError(RuntimeError):
    """Raised when the explorer cannot return a valid UTXO response."""


@dataclass(frozen=True)
class UTXO:
    txid: str
    vout: int
    value_sat: int

    @classmethod
    def from_payload(cls, payload: Any, index: int) -> "UTXO":
        if not isinstance(payload, dict):
            raise UTXOProviderError(f"UTXO at index {index} is not an object.")

        txid = payload.get("txid")
        if not isinstance(txid, str) or len(txid) != 64:
            raise UTXOProviderError(f"UTXO at index {index} has an invalid txid.")
        try:
            int(txid, 16)
        except ValueError as exc:
            raise UTXOProviderError(
                f"UTXO at index {index} has an invalid txid."
            ) from exc

        vout = payload.get("vout")
        if type(vout) is not int or vout < 0:
            raise UTXOProviderError(f"UTXO at index {index} has an invalid vout.")

        value_sat = payload.get("value")
        if type(value_sat) is not int or value_sat <= 0:
            raise UTXOProviderError(
                f"UTXO at index {index} has an invalid satoshi value."
            )

        return cls(txid=txid.lower(), vout=vout, value_sat=value_sat)


def fetch_utxos(
    address: str,
    network: NetworkConfig | None = None,
    timeout: float = 10.0,
) -> list[UTXO]:
    if not address or not address.strip():
        raise ValueError("Address must not be empty.")
    if timeout <= 0:
        raise ValueError("Timeout must be greater than zero.")

    config = network or get_network_config()
    request = urllib.request.Request(
        config.address_utxos_url(address.strip()),
        headers={"Accept": "application/json", "User-Agent": "BitcoinScriptLab/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        logger.warning("Explorer returned HTTP %s while fetching UTXOs.", exc.code)
        raise UTXOProviderError(
            f"Explorer returned HTTP {exc.code} while fetching UTXOs."
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.warning("Could not fetch UTXOs from the explorer: %s", exc)
        raise UTXOProviderError(f"Could not fetch UTXOs from the explorer: {exc}") from exc
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        logger.warning("Explorer returned invalid JSON while fetching UTXOs.")
        raise UTXOProviderError("Explorer returned invalid JSON.") from exc

    if not isinstance(payload, list):
        raise UTXOProviderError("Explorer response must be a JSON array.")

    return [UTXO.from_payload(item, index) for index, item in enumerate(payload)]
