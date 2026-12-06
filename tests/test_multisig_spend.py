import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import bitcoin
from bitcoin.core import CMutableTransaction, CMutableTxIn, CMutableTxOut, COutPoint, CTransaction, b2lx
from bitcoin.core.script import OP_0, SIGHASH_ALL, CScript, SignatureHash
from bitcoin.wallet import CBitcoinSecret, P2PKHBitcoinAddress

from common.utxo import UTXO
from task1_p2pkh.generate_wallet import configure_testnet_encoding, generate_private_key
from task2_multisig import broadcast_multisig, create_multisig, spend_multisig
from task2_multisig.broadcast_multisig import ExplorerError, broadcast_spend
from task2_multisig.create_multisig import derive_p2sh_multisig
from task2_multisig.funding import FundingOutput
from task2_multisig.spend_multisig import sign_spend, verify_spend
from task2_multisig.transaction import build_transaction


class MultisigSpendTests(unittest.TestCase):
    def setUp(self) -> None:
        self.addCleanup(bitcoin.SelectParams, bitcoin.params.NAME)
        network_env = patch.dict(os.environ, {"BITCOIN_NETWORK": "testnet4"})
        network_env.start()
        self.addCleanup(network_env.stop)
        configure_testnet_encoding()
        self.key1 = generate_private_key()
        self.key2 = generate_private_key()
        self.details = derive_p2sh_multisig(self.key1.pub, self.key2.pub)
        self.destination = P2PKHBitcoinAddress.from_pubkey(generate_private_key().pub)
        self.funding = CTransaction.from_tx(CMutableTransaction(
            [CMutableTxIn(COutPoint(bytes.fromhex("35" * 32), 0))],
            [
                CMutableTxOut(1_000, self.destination.to_scriptPubKey()),
                CMutableTxOut(50_000, self.details.script_pubkey),
            ],
        ))
        self.funding_txid = b2lx(self.funding.GetTxid())

    def _sign(self, **overrides) -> CTransaction:
        args = dict(
            key1=self.key1, key2=self.key2, redeem_script=self.details.redeem_script,
            previous_tx=self.funding, txid=self.funding_txid, vout=1,
            destination=str(self.destination), amount_sat=10_000, fee_sat=1_000,
        )
        args.update(overrides)
        return sign_spend(**args)

    def test_builds_vout_payment_and_p2sh_change(self) -> None:
        tx = build_transaction(
            UTXO(self.funding_txid, 1, 50_000), self.destination.to_scriptPubKey(),
            self.details.script_pubkey, 10_000, fee_sat=1_000,
        )
        self.assertEqual(tx.vin[0].prevout, COutPoint(self.funding.GetTxid(), 1))
        self.assertEqual(tx.vin[0].scriptSig, CScript())
        self.assertEqual([out.nValue for out in tx.vout], [10_000, 39_000])
        self.assertEqual(tx.vout[0].scriptPubKey, self.destination.to_scriptPubKey())
        self.assertEqual(tx.vout[1].scriptPubKey, self.details.script_pubkey)

    def test_omits_change_for_exact_spend(self) -> None:
        tx = self._sign(amount_sat=49_000)
        self.assertEqual([out.nValue for out in tx.vout], [49_000])

    def test_rejects_insufficient_amount_invalid_fee_and_dust(self) -> None:
        for amount, fee, error in (
            (50_000, 1_000, "cannot cover"),
            (10_000, -1, "Fee must be"),
            (10_000, 0, "Fee must be"),
            (0, 1_000, "Amount must be"),
            (100, 1_000, "Payment output"),
            (48_900, 1_000, "Change would be dust"),
        ):
            with self.subTest(amount=amount, fee=fee), self.assertRaisesRegex(ValueError, error):
                self._sign(amount_sat=amount, fee_sat=fee)

    def test_rejects_invalid_funding_reference(self) -> None:
        cases = (
            ({"txid": "aa" * 32}, "supplied TXID"),
            ({"vout": 3}, "requested vout"),
            ({"vout": 0}, "does not match the redeem script"),
        )
        for changes, error in cases:
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError, error):
                self._sign(**changes)

    def test_rejects_destination_on_mainnet(self) -> None:
        bitcoin.SelectParams("mainnet")
        mainnet_destination = str(P2PKHBitcoinAddress.from_pubkey(self.key1.pub))
        configure_testnet_encoding()
        with self.assertRaisesRegex(ValueError, "supported testnet address"):
            self._sign(destination=mainnet_destination)

    def test_t08_signed_spend_has_two_sighash_all_signatures(self) -> None:
        tx = self._sign()
        dummy, sig1, sig2, redeem_script = list(tx.vin[0].scriptSig)
        self.assertEqual(dummy, 0)
        self.assertEqual((sig1[-1], sig2[-1]), (SIGHASH_ALL, SIGHASH_ALL))
        self.assertEqual(redeem_script, bytes(self.details.redeem_script))
        verify_spend(CTransaction.deserialize(tx.serialize()), self.funding.vout[1])

    def test_t09_rejects_either_signature_on_its_own(self) -> None:
        tx = CMutableTransaction.from_tx(self._sign())
        _, sig1, sig2, redeem_script = list(tx.vin[0].scriptSig)
        for signature in (sig1, sig2):
            tx.vin[0].scriptSig = CScript([OP_0, signature, redeem_script])
            with self.assertRaisesRegex(ValueError, "two signatures"):
                verify_spend(tx, self.funding.vout[1])

    def test_t10_rejects_a_signature_from_a_third_key(self) -> None:
        tx = CMutableTransaction.from_tx(self._sign())
        _, sig1, sig2, redeem_script = list(tx.vin[0].scriptSig)
        sighash = SignatureHash(self.details.redeem_script, tx, 0, SIGHASH_ALL)
        stranger_sig = generate_private_key().sign(sighash) + bytes([SIGHASH_ALL])
        for first, second in ((stranger_sig, sig2), (sig1, stranger_sig)):
            tx.vin[0].scriptSig = CScript([OP_0, first, second, redeem_script])
            with self.assertRaisesRegex(ValueError, "P2SH script verification failed"):
                verify_spend(tx, self.funding.vout[1])

    def test_rejects_wrong_or_reversed_keys_before_signing(self) -> None:
        with self.assertRaisesRegex(ValueError, "original public-key order"):
            self._sign(key1=self.key2, key2=self.key1)
        with self.assertRaisesRegex(ValueError, "original public-key order"):
            self._sign(key2=generate_private_key())

    def test_rejects_two_encodings_of_the_same_public_key(self) -> None:
        secret = bytes(self.key1)[:32]
        alternate = CBitcoinSecret.from_secret_bytes(secret, compressed=False)
        self.assertNotEqual(self.key1.pub, alternate.pub)
        with self.assertRaisesRegex(ValueError, "distinct public keys"):
            derive_p2sh_multisig(self.key1.pub, alternate.pub)

    def test_rejects_a_pubkey_that_is_not_a_curve_point(self) -> None:
        with self.assertRaisesRegex(ValueError, "valid secp256k1 point"):
            derive_p2sh_multisig(b"\x02" + b"\xff" * 32, self.key2.pub)

    def test_t11_t12_rejects_swapped_signatures_and_missing_dummy(self) -> None:
        tx = CMutableTransaction.from_tx(self._sign())
        _, sig1, sig2, redeem_script = list(tx.vin[0].scriptSig)
        cases = (
            (CScript([OP_0, sig2, sig1, redeem_script]), "P2SH script verification failed"),
            (CScript([sig1, sig2, redeem_script]), "Expected OP_0"),
            (CScript([1, sig1, sig2, redeem_script]), "Expected OP_0"),
        )
        for script_sig, error in cases:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                tx.vin[0].scriptSig = script_sig
                verify_spend(tx, self.funding.vout[1])

    def test_sighash_all_rejects_changed_payment_after_signing(self) -> None:
        tx = CMutableTransaction.from_tx(self._sign())
        tx.vout[0].nValue += 100
        with self.assertRaisesRegex(ValueError, "P2SH script verification failed"):
            verify_spend(tx, self.funding.vout[1])

    def test_sign_cli_reads_two_wifs_and_writes_a_valid_signed_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            key1_file = folder / "key1.wif"
            key2_file = folder / "key2.wif"
            funding_file = folder / "funding.hex"
            output_file = folder / "signed.hex"
            key1_file.write_text(str(self.key1), encoding="ascii")
            key2_file.write_text(str(self.key2), encoding="ascii")
            funding_file.write_text(self.funding.serialize().hex(), encoding="ascii")
            args = [
                "spend_multisig", "--key1-file", str(key1_file), "--key2-file", str(key2_file),
                "--prev-tx-file", str(funding_file), "--txid", self.funding_txid, "--vout", "1",
                "--redeem-script", self.details.redeem_script.hex(), "--destination", str(self.destination),
                "--amount-sat", "10000", "--fee-sat", "1000", "--output", str(output_file),
            ]
            console = io.StringIO()
            with patch("sys.argv", args), redirect_stdout(console):
                spend_multisig.main()
            signed = CTransaction.deserialize(bytes.fromhex(output_file.read_text(encoding="ascii")))
            verify_spend(signed, self.funding.vout[1])
            self.assertIn(b2lx(signed.GetTxid()), console.getvalue())
            self.assertNotIn(str(self.key1), console.getvalue())

    def test_check_utxo_cli_queries_the_derived_address(self) -> None:
        args = [
            "create_multisig", "--pubkeys", self.key1.pub.hex(), self.key2.pub.hex(),
            "--check-utxo", "--funding-txid", self.funding_txid,
        ]
        target = "task2_multisig.create_multisig.inspect_funding"
        console = io.StringIO()
        with patch("sys.argv", args), patch(target, autospec=True) as fetch, redirect_stdout(console):
            fetch.return_value = [FundingOutput(UTXO(self.funding_txid, 1, 50_000), 10, 2)]
            create_multisig.main()
        fetch.assert_called_once_with(str(self.details.address), self.details.script_pubkey.hex(), self.funding_txid)
        self.assertIn(f"{self.funding_txid}:1 = 50000 sat", console.getvalue())
        self.assertIn("Confirmations: 2", console.getvalue())
        self.assertIn("Block height: 10", console.getvalue())
        self.assertIn(f"https://mempool.space/testnet4/tx/{self.funding_txid}", console.getvalue())

    def _explorer_responses(self, outspend, *following):
        responses = [io.BytesIO(self.funding.serialize().hex().encode("ascii"))]
        responses.append(io.BytesIO(json.dumps(outspend).encode("ascii")))
        responses.extend(following)
        return patch("task2_multisig.broadcast_multisig.urlopen", side_effect=responses)

    def test_broadcast_cli_posts_only_signed_hex_and_displays_both_txids(self) -> None:
        tx = self._sign()
        txid = b2lx(tx.GetTxid())
        responses = self._explorer_responses(
            {"spent": False}, io.BytesIO(txid.encode("ascii")), io.BytesIO(b'{"confirmed":false}'),
        )
        with tempfile.TemporaryDirectory() as directory:
            signed_file = Path(directory) / "signed.hex"
            signed_file.write_text(tx.serialize().hex(), encoding="ascii")
            console = io.StringIO()
            args = ["broadcast_multisig", "--signed-tx-file", str(signed_file)]
            with responses as http, patch("sys.argv", args), redirect_stdout(console):
                broadcast_multisig.main()

        requests = [call.args[0] for call in http.call_args_list]
        api = "https://mempool.space/testnet4/api"
        self.assertEqual([request.get_method() for request in requests], ["GET", "GET", "POST", "GET"])
        self.assertEqual([request.full_url for request in requests], [
            f"{api}/tx/{self.funding_txid}/hex", f"{api}/tx/{self.funding_txid}/outspend/1",
            f"{api}/tx", f"{api}/tx/{txid}/status",
        ])
        self.assertEqual(requests[2].data, tx.serialize().hex().encode("ascii"))
        self.assertIn(f"/testnet4/tx/{self.funding_txid}", console.getvalue())
        self.assertIn(f"/testnet4/tx/{txid}", console.getvalue())
        self.assertIn("seen, unconfirmed", console.getvalue())

    def test_broadcast_does_not_resubmit_an_already_seen_transaction(self) -> None:
        tx = self._sign()
        txid = b2lx(tx.GetTxid())
        with self._explorer_responses({"spent": True, "txid": txid}, io.BytesIO(b'{"confirmed":true}')) as http:
            result = broadcast_spend(tx)
        self.assertTrue(result.confirmed)
        self.assertEqual(result.txid, txid)
        self.assertEqual([call.args[0].get_method() for call in http.call_args_list], ["GET"] * 3)

    def test_broadcast_rejects_a_competing_spend_without_posting(self) -> None:
        with self._explorer_responses({"spent": True, "txid": "aa" * 32}) as http:
            with self.assertRaisesRegex(ExplorerError, "spent by another transaction"):
                broadcast_spend(self._sign())
        self.assertEqual([call.args[0].get_method() for call in http.call_args_list], ["GET"] * 2)

    def test_broadcast_rejects_invalid_signature_before_posting(self) -> None:
        tx = CMutableTransaction.from_tx(self._sign())
        tx.vout[0].nValue += 500
        with self._explorer_responses({"spent": False}) as http:
            with self.assertRaisesRegex(ValueError, "P2SH script verification failed"):
                broadcast_spend(tx)
        http.assert_called_once()

    def test_broadcast_rejects_a_different_network_before_requesting(self) -> None:
        tx = self._sign()
        with patch.dict(os.environ, {"BITCOIN_NETWORK": "signet"}), self._explorer_responses({}) as http:
            with self.assertRaisesRegex(ValueError, "configured for Testnet4"):
                broadcast_spend(tx)
        http.assert_not_called()

    def test_broadcast_does_not_retry_when_the_post_fails(self) -> None:
        tx = self._sign()
        txid = b2lx(tx.GetTxid())
        failure = HTTPError("https://mempool.space/testnet4/api/tx", 503, "Unavailable", {}, io.BytesIO())
        with self._explorer_responses({"spent": False}, failure) as http:
            with self.assertRaisesRegex(ExplorerError, txid):
                broadcast_spend(tx)
        self.assertEqual([call.args[0].get_method() for call in http.call_args_list], ["GET", "GET", "POST"])

    def test_broadcast_rejects_an_unexpected_txid(self) -> None:
        with self._explorer_responses({"spent": False}, io.BytesIO(b"a" * 64)) as http:
            with self.assertRaisesRegex(ExplorerError, "unexpected TXID"):
                broadcast_spend(self._sign())
        self.assertEqual(http.call_count, 3)

    def test_status_failure_preserves_the_accepted_txid(self) -> None:
        tx = self._sign()
        txid = b2lx(tx.GetTxid())
        with self._explorer_responses({"spent": False}, io.BytesIO(txid.encode("ascii")), io.BytesIO(b"{}")):
            result = broadcast_spend(tx)
        self.assertEqual(result.txid, txid)
        self.assertIsNone(result.confirmed)
        self.assertIn("confirmed", result.status_error)


if __name__ == "__main__":
    unittest.main()
