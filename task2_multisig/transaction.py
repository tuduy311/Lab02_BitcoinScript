"""Build a one-input transaction spending a legacy P2SH multisig output."""

import re

from bitcoin.core import CheckTransaction, CMutableTransaction, CMutableTxIn, CMutableTxOut, COutPoint, lx
from bitcoin.core.script import CScript

from common.utxo import UTXO
from task1_p2pkh.transaction import MAX_MONEY_SAT, dust_threshold


def build_transaction(
    utxo: UTXO,
    destination_script: CScript,
    change_script: CScript,
    amount_sat: int,
    *,
    fee_sat: int,
) -> CMutableTransaction:
    """Build unsigned payment and optional change outputs with an exact fee."""
    if not re.fullmatch(r"[0-9a-fA-F]{64}", utxo.txid) or int(utxo.txid, 16) == 0:
        raise ValueError("Funding TXID must be a nonzero 64-character hexadecimal string.")
    if type(utxo.vout) is not int or not 0 <= utxo.vout < 0xFFFFFFFF:
        raise ValueError("Funding vout must be a valid output index.")
    if type(utxo.value_sat) is not int or not 0 < utxo.value_sat <= MAX_MONEY_SAT:
        raise ValueError("UTXO value is out of range.")
    if type(amount_sat) is not int or not 0 < amount_sat <= MAX_MONEY_SAT:
        raise ValueError("Amount must be a positive integer in satoshis.")
    if type(fee_sat) is not int or fee_sat <= 0:
        raise ValueError("Fee must be a positive integer in satoshis.")

    change_sat = utxo.value_sat - amount_sat - fee_sat
    if change_sat < 0:
        raise ValueError("UTXO cannot cover the amount and fee.")

    payment = CMutableTxOut(amount_sat, destination_script)
    if amount_sat < dust_threshold(payment):
        raise ValueError("Payment output is below the dust threshold.")
    outputs = [payment]
    if change_sat:
        change = CMutableTxOut(change_sat, change_script)
        if change_sat < dust_threshold(change):
            raise ValueError("Change would be dust. Adjust the amount or choose another UTXO.")
        outputs.append(change)

    tx = CMutableTransaction([CMutableTxIn(COutPoint(lx(utxo.txid), utxo.vout))], outputs)
    CheckTransaction(tx)
    return tx
