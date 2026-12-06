import os
from dataclasses import dataclass


@dataclass(frozen=True)
class NetworkConfig:
    name: str
    explorer_api_base_url: str

    def address_utxos_url(self, address: str) -> str:
        from urllib.parse import quote

        return f"{self.explorer_api_base_url}/address/{quote(address, safe='')}/utxo"

    def broadcast_tx_url(self) -> str:
        return f"{self.explorer_api_base_url}/tx"


TESTNET4 = NetworkConfig(
    name="testnet4",
    explorer_api_base_url="https://mempool.space/testnet4/api",
)


def get_network_config(network_name: str | None = None) -> NetworkConfig:
    selected = (network_name or os.environ.get("BITCOIN_NETWORK") or "testnet4")
    selected = selected.strip().lower()
    if selected != TESTNET4.name:
        raise ValueError(
            f"Unsupported network {selected!r}; this project is configured for Testnet4."
        )
    return TESTNET4
