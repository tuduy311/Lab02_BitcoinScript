import tempfile
import unittest
from pathlib import Path

import bitcoin
from bitcoin.core import CMutableTransaction, CMutableTxIn, CMutableTxOut, COutPoint, b2lx
from bitcoin.core.script import SIGHASH_ALL
from bitcoin.wallet import P2PKHBitcoinAddress

from common.utxo import UTXO
from task1_p2pkh.generate_wallet import configure_testnet_encoding, generate_private_key
from task1_p2pkh.spend_p2pkh import read_key, sign_spend, verify_funding_utxo


class P2PKHLocalTests(unittest.TestCase):
    def setUp(self) -> None:
        previous_chain = bitcoin.params.NAME
        self.addCleanup(bitcoin.SelectParams, previous_chain)
        configure_testnet_encoding()

    def test_wallet_testnet_wif_and_public_key_round_trip(self) -> None:
        key = generate_private_key()
        address = P2PKHBitcoinAddress.from_pubkey(key.pub)
        with tempfile.TemporaryDirectory() as temp_dir:
            key_file = Path(temp_dir) / "test.wif"
            key_file.write_text(str(key), encoding="ascii")
            reloaded = read_key(key_file)
        self.assertTrue(key.is_compressed)
        self.assertEqual(reloaded.pub, key.pub)
        self.assertEqual(key.nVersion, 239)
        self.assertEqual(address.nVersion, 111)

    def test_signs_and_verifies_the_requested_funding_output(self) -> None:
        key = generate_private_key()
        source = P2PKHBitcoinAddress.from_pubkey(key.pub)
        receiver = P2PKHBitcoinAddress.from_pubkey(generate_private_key().pub)
        funding_tx = CMutableTransaction(
            [CMutableTxIn(COutPoint(bytes.fromhex("11" * 32), 1))],
            [
                CMutableTxOut(1_000, receiver.to_scriptPubKey()),
                CMutableTxOut(20_000, source.to_scriptPubKey()),
            ],
        )
        funding_txid = b2lx(funding_tx.GetTxid())
        tx = sign_spend(key, funding_tx, funding_txid, 1, str(receiver), 10_000, fee_rate=2)
        signature, public_key = tuple(tx.vin[0].scriptSig)
        self.assertEqual(signature[-1], SIGHASH_ALL)
        self.assertEqual(public_key, key.pub)
        self.assertEqual(tx.vin[0].prevout.hash, funding_tx.GetTxid())
        self.assertEqual(tx.vin[0].prevout.n, 1)
        self.assertEqual(tx.vout[0].nValue, 10_000)
        self.assertEqual(tx.vout[0].scriptPubKey, receiver.to_scriptPubKey())
        self.assertEqual(tx.vout[1].scriptPubKey, source.to_scriptPubKey())
        paid_fee = 20_000 - sum(out.nValue for out in tx.vout)
        self.assertGreaterEqual(paid_fee, 2 * len(tx.serialize()))

        with self.assertRaisesRegex(ValueError, "supplied key"):
            sign_spend(key, funding_tx, funding_txid, 0, str(receiver), 600, fee_sat=400)
        with self.assertRaisesRegex(ValueError, "supplied TXID"):
            sign_spend(key, funding_tx, "00" * 32, 1, str(receiver), 10_000, fee_rate=2)

    def test_broadcast_guard_requires_matching_unspent_output(self) -> None:
        utxo = UTXO("ab" * 32, 1, 20_000)
        verify_funding_utxo([utxo], utxo.txid.upper(), 1, 20_000)

        with self.assertRaisesRegex(ValueError, "not currently unspent"):
            verify_funding_utxo([], utxo.txid, 1, 20_000)
        with self.assertRaisesRegex(ValueError, "does not match"):
            verify_funding_utxo([utxo], utxo.txid, 1, 19_000)


if __name__ == "__main__":
    unittest.main()
