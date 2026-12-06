import argparse
import re
from pathlib import Path

import bitcoin
from bitcoin.base58 import Base58Error, CBase58Data
from bitcoin.core import CheckTransaction, CTransaction, ValidationError, b2lx
from bitcoin.core.script import CScript, SIGHASH_ALL, SignatureHash
from bitcoin.core.scripteval import (
    SCRIPT_VERIFY_CLEANSTACK,
    SCRIPT_VERIFY_P2SH,
    SCRIPT_VERIFY_SIGPUSHONLY,
    VerifyScript,
)
from bitcoin.core.serialize import SerializationError
from bitcoin.wallet import (
    CBase58BitcoinAddress,
    CBitcoinAddress,
    CBitcoinAddressError,
    CBitcoinSecret,
    P2PKHBitcoinAddress,
)

from common.broadcast import (
    BroadcastError,
    broadcast_transaction,
    save_broadcast_txid,
)
from common.utxo import UTXO, UTXOProviderError, fetch_utxos
from task1_p2pkh.generate_wallet import (
    DEFAULT_KEY_FILE,
    SECP256K1_ORDER,
    configure_testnet_encoding,
)
from task1_p2pkh.transaction import build_transaction


def read_key(path: Path) -> CBitcoinSecret:
    try:
        wif = CBase58Data(path.read_text(encoding="ascii").strip())
    except (Base58Error, ValueError):
        raise ValueError("Key file must contain a valid testnet WIF.") from None
    if wif.nVersion != bitcoin.params.BASE58_PREFIXES["SECRET_KEY"]:
        raise ValueError("Key file must contain a testnet WIF.")
    compressed = len(wif) == 33 and wif[32] == 1
    if len(wif) != 32 and not compressed:
        raise ValueError("Key file contains an invalid WIF payload.")
    if not 0 < int.from_bytes(wif[:32], "big") < SECP256K1_ORDER:
        raise ValueError("Key file contains an invalid private key.")
    return CBitcoinSecret.from_secret_bytes(wif[:32], compressed=compressed)


def sign_spend(
    key: CBitcoinSecret,
    previous_tx: CTransaction,
    txid: str,
    vout: int,
    destination: str,
    amount_sat: int,
    *,
    fee_sat: int | None = None,
    fee_rate: int | None = None,
) -> CTransaction:
    """Build, sign and verify one P2PKH input using the funding transaction."""
    actual_txid = b2lx(previous_tx.GetTxid())
    if txid.lower() != actual_txid:
        raise ValueError("Funding transaction does not match the supplied TXID.")
    if type(vout) is not int or not 0 <= vout < len(previous_tx.vout):
        raise ValueError("Funding transaction does not contain the requested vout.")
    previous_output = previous_tx.vout[vout]
    source_script = P2PKHBitcoinAddress.from_pubkey(key.pub).to_scriptPubKey()
    if previous_output.scriptPubKey != source_script:
        raise ValueError("Funding output is not P2PKH for the supplied key.")
    try:
        address = CBitcoinAddress(destination)
    except (CBitcoinAddressError, ValueError, AssertionError):
        # python-bitcoinlib 0.12.2 can assert when it decodes a witness version > 0.
        raise ValueError("Destination must be a supported testnet address.") from None
    if isinstance(address, CBase58BitcoinAddress) and len(address) != 20:
        raise ValueError("Destination must be a supported testnet address.")
    destination_script = address.to_scriptPubKey()

    utxo = UTXO(actual_txid, vout, previous_output.nValue)
    tx = build_transaction(
        utxo, destination_script, source_script, amount_sat,
        fee_sat=fee_sat, fee_rate=fee_rate, compressed_key=key.is_compressed,
    )
    sighash = SignatureHash(source_script, tx, 0, SIGHASH_ALL)
    signature = key.sign(sighash) + bytes([SIGHASH_ALL])
    tx.vin[0].scriptSig = CScript([signature, key.pub])
    CheckTransaction(tx)
    VerifyScript(
        tx.vin[0].scriptSig,
        previous_output.scriptPubKey,
        tx,
        0,
        flags=(SCRIPT_VERIFY_P2SH, SCRIPT_VERIFY_SIGPUSHONLY, SCRIPT_VERIFY_CLEANSTACK),
    )
    return CTransaction.from_tx(tx)


def verify_funding_utxo(
    utxos: list[UTXO],
    txid: str,
    vout: int,
    value_sat: int,
) -> None:
    matching = next(
        (utxo for utxo in utxos if utxo.txid == txid.lower() and utxo.vout == vout),
        None,
    )
    if matching is None:
        raise ValueError("Funding output is not currently unspent on Testnet4.")
    if matching.value_sat != value_sat:
        raise ValueError("Explorer UTXO value does not match the funding transaction.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Sign and verify a P2PKH spend locally.")
    parser.add_argument("--key-file", type=Path, default=DEFAULT_KEY_FILE)
    parser.add_argument("--prev-tx-file", type=Path, required=True, help="Funding transaction hex file.")
    parser.add_argument("--txid", required=True, help="Expected funding TXID displayed by the explorer.")
    parser.add_argument("--vout", type=int, required=True)
    parser.add_argument("--destination", required=True)
    parser.add_argument("--amount-sat", type=int, required=True)
    parser.add_argument(
        "--broadcast",
        action="store_true",
        help="Broadcast the verified transaction to the configured network.",
    )
    fees = parser.add_mutually_exclusive_group(required=True)
    fees.add_argument("--fee-sat", type=int)
    fees.add_argument("--fee-rate", type=int, help="Integer sat/vB, based on an upper size estimate.")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-fA-F]{64}", args.txid):
        parser.error("--txid must contain exactly 64 hexadecimal characters.")

    try:
        configure_testnet_encoding()
        previous_tx = CTransaction.deserialize(
            bytes.fromhex(args.prev_tx_file.read_text(encoding="ascii"))
        )
        key = read_key(args.key_file)
        tx = sign_spend(
            key, previous_tx, args.txid, args.vout,
            args.destination, args.amount_sat, fee_sat=args.fee_sat, fee_rate=args.fee_rate,
        )
    except (OSError, SerializationError, ValidationError, ValueError) as exc:
        parser.error(str(exc))

    raw_tx = tx.serialize()
    fee = previous_tx.vout[args.vout].nValue - sum(output.nValue for output in tx.vout)
    try:
        broadcast_txid = None
        if args.broadcast:
            address = str(P2PKHBitcoinAddress.from_pubkey(key.pub))
            verify_funding_utxo(
                fetch_utxos(address),
                args.txid,
                args.vout,
                previous_tx.vout[args.vout].nValue,
            )
            broadcast_txid = broadcast_transaction(raw_tx.hex())
            txid_file = Path(__file__).resolve().parents[1] / "evidence" / "broadcast_txids.txt"
            save_broadcast_txid(broadcast_txid, txid_file)
            expected_txid = b2lx(tx.GetTxid())
            if broadcast_txid != expected_txid:
                raise BroadcastError(
                    f"Explorer accepted TXID {broadcast_txid}, but local TXID is "
                    f"{expected_txid}."
                )
    except (BroadcastError, UTXOProviderError, ValueError) as exc:
        parser.error(str(exc))

    print("Local VerifyScript: passed")
    print(f"Fee: {fee} sat, size: {len(raw_tx)} vB")
    print(f"TXID: {b2lx(tx.GetTxid())}")
    print(f"Raw transaction: {raw_tx.hex()}")
    if broadcast_txid is not None:
        print(f"Broadcast TXID: {broadcast_txid}")
        print(f"TXID saved to: {txid_file}")


if __name__ == "__main__":
    main()
