from bitcoin.core import (
    COIN,
    CMutableTransaction,
    CMutableTxIn,
    CMutableTxOut,
    COutPoint,
    lx,
)
from bitcoin.core.script import CScript

from common.utxo import UTXO


MAX_MONEY_SAT = 21_000_000 * COIN


def dust_threshold(output: CMutableTxOut) -> int:
    """Dust threshold in satoshis at Bitcoin Core's default 3 sat/vB dust rate."""
    # Core uses a discounted 67-byte spend estimate for witness outputs.
    spend_size = 67 if output.scriptPubKey.is_witness_scriptpubkey() else 148
    return 3 * (len(output.serialize()) + spend_size)


def build_transaction(
    utxo: UTXO,
    destination_script: CScript,
    change_script: CScript,
    amount_sat: int,
    *,
    fee_sat: int | None = None,
    fee_rate: int | None = None,
    compressed_key: bool = True,
) -> CMutableTransaction:
    """Build a one-input P2PKH spend with an exact fee or a sat/vB target."""
    if not 0 < utxo.value_sat <= MAX_MONEY_SAT:
        raise ValueError("UTXO value is out of range.")
    if type(amount_sat) is not int or not 0 < amount_sat <= MAX_MONEY_SAT:
        raise ValueError("Amount must be a positive integer in satoshis.")
    if (fee_sat is None) == (fee_rate is None):
        raise ValueError("Specify either an exact fee (sat) or a fee rate (sat/vB).")

    payment = CMutableTxOut(amount_sat, destination_script)
    change = CMutableTxOut(0, change_script)
    if amount_sat < dust_threshold(payment):
        raise ValueError("Payment output is below the dust threshold.")
    tx = CMutableTransaction(
        [CMutableTxIn(COutPoint(lx(utxo.txid), utxo.vout))],
        [payment],
    )
    remaining_sat = utxo.value_sat - amount_sat

    if fee_rate is not None:
        if type(fee_rate) is not int or fee_rate <= 0:
            raise ValueError("Fee rate must be a positive integer in sat/vB.")
        # The unsigned input has an empty scriptSig. Allow 73 bytes for
        # DER signature + sighash byte, plus the public key and both pushes.
        pubkey_size = 33 if compressed_key else 65
        one_output_vsize = len(tx.serialize()) + 73 + pubkey_size + 2
        fee_sat = one_output_vsize * fee_rate
        if remaining_sat > fee_sat:
            fee_sat += len(change.serialize()) * fee_rate
    elif type(fee_sat) is not int or fee_sat <= 0:
        raise ValueError("Fee must be a positive integer in satoshis.")

    change_sat = remaining_sat - fee_sat
    if change_sat < 0:
        raise ValueError("UTXO cannot cover the amount and fee.")
    if change_sat:
        if change_sat < dust_threshold(change):
            raise ValueError("Change would be dust. Adjust the amount or choose another UTXO.")
        change.nValue = change_sat
        tx.vout.append(change)
    return tx
