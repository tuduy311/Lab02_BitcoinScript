"""Sign and verify a legacy 2-of-2 P2SH spend using two local WIF files."""

import argparse
from pathlib import Path

from bitcoin.core import CheckTransaction, CTransaction, CTxOut, ValidationError, b2lx
from bitcoin.core.script import OP_0, SIGHASH_ALL, CScript, CScriptInvalidError, SignatureHash
from bitcoin.core.scripteval import (
    SCRIPT_VERIFY_CLEANSTACK,
    SCRIPT_VERIFY_NULLDUMMY,
    SCRIPT_VERIFY_P2SH,
    SCRIPT_VERIFY_SIGPUSHONLY,
    EvalScriptError,
    VerifyScript,
    VerifyScriptError,
)
from bitcoin.core.serialize import SerializationError
from bitcoin.wallet import CBase58BitcoinAddress, CBitcoinAddress, CBitcoinAddressError, CBitcoinSecret

from common.utxo import UTXO
from task1_p2pkh.generate_wallet import configure_testnet_encoding
from task1_p2pkh.spend_p2pkh import read_key
from task2_multisig.create_multisig import (
    DEFAULT_KEY1_FILE,
    DEFAULT_KEY2_FILE,
    build_multisig_redeem_script,
    derive_p2sh_multisig,
)
from task2_multisig.transaction import build_transaction


VERIFY_FLAGS = (
    SCRIPT_VERIFY_P2SH,
    SCRIPT_VERIFY_SIGPUSHONLY,
    SCRIPT_VERIFY_CLEANSTACK,
    SCRIPT_VERIFY_NULLDUMMY,
)


def funding_output(funding_tx: CTransaction, txid: str, vout: int) -> CTxOut:
    if b2lx(funding_tx.GetTxid()) != txid.lower():
        raise ValueError("Funding transaction does not match the supplied TXID.")
    if type(vout) is not int or not 0 <= vout < len(funding_tx.vout):
        raise ValueError("Funding transaction does not contain the requested vout.")
    return funding_tx.vout[vout]


def verify_spend(tx: CTransaction, previous_output: CTxOut) -> None:
    """Verify the lab's one-input, legacy 2-of-2 P2SH spending format."""
    CheckTransaction(tx)
    if len(tx.vin) != 1 or tx.has_witness():
        raise ValueError("Expected one legacy P2SH input.")
    if not previous_output.scriptPubKey.is_p2sh():
        raise ValueError("Funding output must be P2SH.")
    if sum(output.nValue for output in tx.vout) >= previous_output.nValue:
        raise ValueError("Transaction outputs must leave a positive fee.")

    script_sig = tx.vin[0].scriptSig
    try:
        pushes = list(script_sig)
        if len(pushes) != 4 or pushes[0] != 0 or not all(
            isinstance(push, bytes) and push for push in pushes[1:]
        ):
            raise ValueError("Expected OP_0, two signatures, and a redeem script.")
        _, sig1, sig2, redeem_bytes = pushes
        if sig1[-1] != SIGHASH_ALL or sig2[-1] != SIGHASH_ALL:
            raise ValueError("Both signatures must use SIGHASH_ALL.")
        redeem_script = CScript(redeem_bytes)
        operations = list(redeem_script)
        if len(operations) != 5 or redeem_script != build_multisig_redeem_script(
            operations[1], operations[2]
        ):
            raise ValueError("Expected a 2-of-2 redeem script with distinct public keys.")
        VerifyScript(script_sig, previous_output.scriptPubKey, tx, 0, flags=VERIFY_FLAGS)
    except (CScriptInvalidError, EvalScriptError, VerifyScriptError) as exc:
        raise ValueError("P2SH script verification failed.") from exc


def sign_spend(
    key1: CBitcoinSecret,
    key2: CBitcoinSecret,
    redeem_script: CScript,
    previous_tx: CTransaction,
    txid: str,
    vout: int,
    destination: str,
    amount_sat: int,
    *,
    fee_sat: int,
) -> CTransaction:
    """Build, sign and verify a spend using the selected testnet encoding."""
    previous_output = funding_output(previous_tx, txid, vout)
    details = derive_p2sh_multisig(key1.pub, key2.pub)
    if redeem_script != details.redeem_script:
        raise ValueError("Keys must match the redeem script in the original public-key order.")
    if previous_output.scriptPubKey != details.script_pubkey:
        raise ValueError("Funding output does not match the redeem script.")

    try:
        address = CBitcoinAddress(destination)
    except (CBitcoinAddressError, ValueError, AssertionError):
        raise ValueError("Destination must be a supported testnet address.") from None
    if isinstance(address, CBase58BitcoinAddress) and len(address) != 20:
        raise ValueError("Destination must be a supported testnet address.")

    utxo = UTXO(txid, vout, previous_output.nValue)
    tx = build_transaction(
        utxo, address.to_scriptPubKey(), details.script_pubkey, amount_sat, fee_sat=fee_sat
    )
    sighash = SignatureHash(redeem_script, tx, 0, SIGHASH_ALL)
    sig1 = key1.sign(sighash) + bytes([SIGHASH_ALL])
    sig2 = key2.sign(sighash) + bytes([SIGHASH_ALL])
    tx.vin[0].scriptSig = CScript([OP_0, sig1, sig2, redeem_script])
    signed_tx = CTransaction.from_tx(tx)
    verify_spend(signed_tx, previous_output)
    return signed_tx


def main() -> None:
    parser = argparse.ArgumentParser(description="Sign and verify a 2-of-2 P2SH spend locally.")
    parser.add_argument("--key1-file", type=Path, default=DEFAULT_KEY1_FILE)
    parser.add_argument("--key2-file", type=Path, default=DEFAULT_KEY2_FILE)
    parser.add_argument("--redeem-script", required=True, help="Redeem script hex in original key order.")
    parser.add_argument("--prev-tx-file", type=Path, required=True, help="Funding transaction hex file.")
    parser.add_argument("--txid", required=True)
    parser.add_argument("--vout", type=int, required=True)
    parser.add_argument("--destination", required=True)
    parser.add_argument("--amount-sat", type=int, required=True)
    parser.add_argument("--fee-sat", type=int, required=True)
    parser.add_argument("--output", type=Path, help="Write signed transaction hex to a new file.")
    args = parser.parse_args()

    try:
        configure_testnet_encoding()
        previous_tx = CTransaction.deserialize(bytes.fromhex(args.prev_tx_file.read_text(encoding="ascii")))
        tx = sign_spend(
            read_key(args.key1_file), read_key(args.key2_file), CScript(bytes.fromhex(args.redeem_script)),
            previous_tx, args.txid, args.vout, args.destination, args.amount_sat, fee_sat=args.fee_sat,
        )
        raw_hex = tx.serialize().hex()
        if args.output is not None:
            with args.output.open("x", encoding="ascii") as output:
                output.write(raw_hex + "\n")
    except (OSError, SerializationError, ValidationError, ValueError) as exc:
        parser.error(str(exc))

    print("Local VerifyScript: passed")
    print(f"Fee: {args.fee_sat} sat, size: {len(raw_hex) // 2} vB")
    print(f"TXID: {b2lx(tx.GetTxid())}")
    if args.output is None:
        print(f"Raw transaction: {raw_hex}")
    else:
        print(f"Signed transaction saved to {args.output}")


if __name__ == "__main__":
    main()
