import argparse
import os
from pathlib import Path
from secrets import randbelow

import bitcoin
from bitcoin.wallet import CBitcoinSecret, P2PKHBitcoinAddress

from common.network import get_network_config


DEFAULT_KEY_FILE = Path("secrets/p2pkh.wif")
SECP256K1_ORDER = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141


def configure_testnet_encoding() -> str:
    """Select the testnet address/WIF prefixes for this CLI process."""
    network = get_network_config()
    # The library's testnet prefixes also apply to Testnet4. No RPC is used here.
    bitcoin.SelectParams("testnet")
    return network.name


def generate_private_key() -> CBitcoinSecret:
    scalar = randbelow(SECP256K1_ORDER - 1) + 1
    return CBitcoinSecret.from_secret_bytes(scalar.to_bytes(32, "big"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a local P2PKH testnet key.")
    parser.add_argument("--key-file", type=Path, default=DEFAULT_KEY_FILE)
    args = parser.parse_args()
    if args.key_file.suffix != ".wif":
        parser.error("--key-file must end in .wif (ignored by Git).")

    try:
        network = configure_testnet_encoding()
        key = generate_private_key()
        address = P2PKHBitcoinAddress.from_pubkey(key.pub)
        args.key_file.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(args.key_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as wallet_file:
            wallet_file.write(f"{key}\n")
    except FileExistsError:
        parser.error("Key file already exists. Choose a different .wif file.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    print(f"Network: {network}")
    print(f"Public key: {key.pub.hex()}")
    print(f"P2PKH address: {address}")


if __name__ == "__main__":
    main()
