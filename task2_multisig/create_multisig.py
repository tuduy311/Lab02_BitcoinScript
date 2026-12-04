import argparse
import os
from dataclasses import dataclass
from pathlib import Path

from bitcoin.core import Hash160
from bitcoin.core.script import OP_2, OP_CHECKMULTISIG, OP_EQUAL, OP_HASH160, CScript
from bitcoin.wallet import CBitcoinSecret, P2SHBitcoinAddress

from common.utxo import fetch_utxos
from task1_p2pkh.generate_wallet import configure_testnet_encoding, generate_private_key

DEFAULT_KEY1_FILE = Path("secrets/multisig_key1.wif")
DEFAULT_KEY2_FILE = Path("secrets/multisig_key2.wif")


@dataclass(frozen=True)
class MultisigDetails:
    """Reproducible 2-of-2 P2SH multisig script and address metadata."""

    pubkey1: bytes
    pubkey2: bytes
    redeem_script: CScript
    script_hash: bytes
    address: P2SHBitcoinAddress
    script_pubkey: CScript


def validate_pubkey(pubkey: bytes, label: str = "Public key") -> bytes:
    """Validate SEC-encoded compressed (33B) or uncompressed (65B) public key."""
    if not isinstance(pubkey, (bytes, bytearray)):
        raise ValueError(f"{label} must be bytes.")
    raw = bytes(pubkey)
    if len(raw) == 33 and raw[0] in (0x02, 0x03):
        return raw
    if len(raw) == 65 and raw[0] == 0x04:
        return raw
    raise ValueError(f"{label} must be a 33-byte compressed or 65-byte uncompressed SEC key.")


def build_multisig_redeem_script(pubkey1: bytes, pubkey2: bytes) -> CScript:
    """Build a deterministic 2-of-2 redeemScript: OP_2 <PK1> <PK2> OP_2 OP_CHECKMULTISIG."""
    pk1 = validate_pubkey(pubkey1, "Public key 1")
    pk2 = validate_pubkey(pubkey2, "Public key 2")
    if pk1 == pk2:
        raise ValueError("2-of-2 multisig requires two distinct public keys.")
    return CScript([OP_2, pk1, pk2, OP_2, OP_CHECKMULTISIG])


def derive_p2sh_multisig(pubkey1: bytes, pubkey2: bytes) -> MultisigDetails:
    """Derive redeemScript, HASH160, testnet P2SH address, and scriptPubKey."""
    pk1 = validate_pubkey(pubkey1, "Public key 1")
    pk2 = validate_pubkey(pubkey2, "Public key 2")
    redeem_script = build_multisig_redeem_script(pk1, pk2)
    script_hash = Hash160(redeem_script)
    address = P2SHBitcoinAddress.from_redeemScript(redeem_script)
    script_pubkey = address.to_scriptPubKey()

    expected_script_pubkey = CScript([OP_HASH160, script_hash, OP_EQUAL])
    if script_pubkey != expected_script_pubkey or bytes(address) != script_hash:
        raise ValueError("Derived P2SH scriptPubKey does not match HASH160(redeemScript).")

    return MultisigDetails(
        pubkey1=pk1,
        pubkey2=pk2,
        redeem_script=redeem_script,
        script_hash=script_hash,
        address=address,
        script_pubkey=script_pubkey,
    )


def _write_wif_secret(path: Path, key: CBitcoinSecret) -> None:
    if path.suffix != ".wif":
        raise ValueError("Key file must end in .wif (ignored by Git).")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as wallet_file:
        wallet_file.write(f"{key}\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create 2-of-2 P2SH multisig keys, redeemScript, and testnet address."
    )
    parser.add_argument("--key1-file", type=Path, default=DEFAULT_KEY1_FILE)
    parser.add_argument("--key2-file", type=Path, default=DEFAULT_KEY2_FILE)
    parser.add_argument(
        "--pubkeys",
        nargs=2,
        metavar=("PK1_HEX", "PK2_HEX"),
        help="Reproduce redeemScript and P2SH address from two existing hex public keys.",
    )
    parser.add_argument(
        "--check-utxo",
        action="store_true",
        help="Query Testnet4 explorer for UTXOs at the derived P2SH address.",
    )
    args = parser.parse_args()

    try:
        network = configure_testnet_encoding()
        if args.pubkeys:
            pk1 = bytes.fromhex(args.pubkeys[0])
            pk2 = bytes.fromhex(args.pubkeys[1])
        else:
            key1 = generate_private_key()
            key2 = generate_private_key()
            _write_wif_secret(args.key1_file, key1)
            _write_wif_secret(args.key2_file, key2)
            pk1 = key1.pub
            pk2 = key2.pub

        details = derive_p2sh_multisig(pk1, pk2)
    except FileExistsError:
        parser.error("Key file already exists. Choose different .wif paths or pass --pubkeys.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))

    print(f"Network: {network}")
    print(f"Public key 1: {details.pubkey1.hex()}")
    print(f"Public key 2: {details.pubkey2.hex()}")
    print(f"Redeem script (hex): {details.redeem_script.hex()}")
    print(f"Redeem script Hash160: {details.script_hash.hex()}")
    print(f"P2SH address: {details.address}")
    print(f"scriptPubKey (hex): {details.script_pubkey.hex()}")

    if args.check_utxo:
        utxos = fetch_utxos(str(details.address), network_name=network)
        print(f"UTXOs found: {len(utxos)}")
        for utxo in utxos:
            print(f"  - {utxo.txid}:{utxo.vout} = {utxo.value_sat} sat")


if __name__ == "__main__":
    main()
