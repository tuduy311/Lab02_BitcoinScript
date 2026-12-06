"""M13 and M25: negative P2PKH cases and offline CLI smoke test."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import bitcoin
from bitcoin.core import CMutableTransaction, CMutableTxIn, CMutableTxOut, COutPoint, CTransaction, b2lx
from bitcoin.core.script import CScript, SIGHASH_ALL, SignatureHash
from bitcoin.core.scripteval import VerifyScript, VerifyScriptError
from bitcoin.wallet import P2PKHBitcoinAddress

from task1_p2pkh.generate_wallet import configure_testnet_encoding, generate_private_key
from task1_p2pkh.spend_p2pkh import sign_spend


def funding_transaction(address):
    return CMutableTransaction(
        [CMutableTxIn(COutPoint(bytes.fromhex("12" * 32), 0))],
        [CMutableTxOut(74_000, address.to_scriptPubKey())],
    )


class P2PKHAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(bitcoin.SelectParams, bitcoin.params.NAME)
        configure_testnet_encoding()
        self.key = generate_private_key()
        self.source = P2PKHBitcoinAddress.from_pubkey(self.key.pub)
        self.funding = funding_transaction(self.source)
        self.receiver = P2PKHBitcoinAddress.from_pubkey(generate_private_key().pub)

    def spend(self, amount=72_000, fee=454, destination=None):
        return sign_spend(
            self.key, self.funding, b2lx(self.funding.GetTxid()), 0,
            str(self.receiver) if destination is None else destination, amount, fee_sat=fee,
        )

    def test_t03_script_rejects_signature_from_wrong_private_key(self):
        tx = CMutableTransaction.from_tx(self.spend())
        script = self.funding.vout[0].scriptPubKey
        digest = SignatureHash(script, tx, 0, SIGHASH_ALL)
        wrong_signature = generate_private_key().sign(digest) + bytes([SIGHASH_ALL])
        # Keep the owner's public key so the hash check passes before CHECKSIG.
        tx.vin[0].scriptSig = CScript([wrong_signature, self.key.pub])
        with self.assertRaises(VerifyScriptError):
            VerifyScript(tx.vin[0].scriptSig, script, tx, 0)

    def test_t04_rejects_overspend_negative_fee_and_dust_change(self):
        for amount, fee, message in [
            (74_000, 1, "cannot cover"), (72_000, -1, "positive integer"),
            (73_500, 454, "Change would be dust"),
        ]:
            with self.subTest(amount=amount, fee=fee), self.assertRaisesRegex(ValueError, message):
                self.spend(amount, fee)

    def test_rejects_mainnet_and_malformed_destination(self):
        for destination in ("1BoatSLRHtKNngkdXEeobR76b53LETtpyT", "bad-address"):
            with self.subTest(destination=destination), self.assertRaisesRegex(ValueError, "destination|Destination"):
                self.spend(destination=destination)

    def test_m25_wallet_and_spend_cli_offline(self):
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            key_file = Path(directory) / "test.wif"
            previous_file = Path(directory) / "funding.hex"
            wallet = subprocess.check_output(
                [sys.executable, "-m", "task1_p2pkh.generate_wallet", "--key-file", str(key_file)],
                cwd=repo, text=True,
            )
            source = P2PKHBitcoinAddress(wallet.split("P2PKH address: ")[1].strip())
            funding = funding_transaction(source)
            previous_file.write_text(funding.serialize().hex(), encoding="ascii")
            result = subprocess.check_output(
                [sys.executable, "-m", "task1_p2pkh.spend_p2pkh",
                 "--key-file", str(key_file), "--prev-tx-file", str(previous_file),
                 "--txid", b2lx(funding.GetTxid()), "--vout", "0",
                 "--destination", str(self.receiver), "--amount-sat", "72000", "--fee-sat", "454"],
                cwd=repo, text=True,
            )
        self.assertIn("Local VerifyScript: passed", result)
        tx = CTransaction.deserialize(bytes.fromhex(result.split("Raw transaction: ")[1].strip()))
        self.assertIn(f"TXID: {b2lx(tx.GetTxid())}", result)
        self.assertEqual(tx.vin[0].prevout, COutPoint(funding.GetTxid(), 0))
        self.assertEqual([(o.nValue, o.scriptPubKey) for o in tx.vout],
                         [(72_000, self.receiver.to_scriptPubKey()), (1_546, source.to_scriptPubKey())])
        VerifyScript(tx.vin[0].scriptSig, funding.vout[0].scriptPubKey, tx, 0)
