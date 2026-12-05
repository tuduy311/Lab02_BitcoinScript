import io
import json
import os
import unittest
from unittest.mock import call, patch

from common.utxo import UTXO, UTXOProviderError
from task2_multisig.funding import FundingOutput, inspect_funding


API = "https://mempool.space/testnet4/api"
ADDRESS = "test-fixture-p2sh-address"
SCRIPT = "a914" + "11" * 20 + "87"
TXID = "aa" * 32
OTHER_TXID = "bb" * 32


def _response(payload) -> io.BytesIO:
    return io.BytesIO(json.dumps(payload).encode("ascii"))


class MultisigFundingTests(unittest.TestCase):
    def setUp(self) -> None:
        network = patch.dict(os.environ, {"BITCOIN_NETWORK": "testnet4"})
        network.start()
        self.addCleanup(network.stop)

    def _inspect(self, utxos, responses, txid=None):
        with (
            patch("common.utxo.urllib.request.urlopen", return_value=_response(utxos)) as utxo_request,
            patch("task2_multisig.funding.urlopen", side_effect=responses) as funding_request,
        ):
            result = inspect_funding(ADDRESS, SCRIPT, txid)
        self.assertEqual(utxo_request.call_args.args[0].full_url, f"{API}/address/{ADDRESS}/utxo")
        return result, funding_request.call_args_list

    def test_confirmed_matching_outputs_share_transaction_and_tip_lookup(self) -> None:
        utxos = [{"txid": TXID, "vout": 0, "value": 10_000}, {"txid": TXID, "vout": 1, "value": 20_000}]
        transaction = {
            "txid": TXID,
            "vout": [{"scriptpubkey": SCRIPT, "value": 10_000}, {"scriptpubkey": SCRIPT, "value": 20_000}],
            "status": {"confirmed": True, "block_height": 100},
        }
        result, requests = self._inspect(utxos, [_response(transaction), io.BytesIO(b"102\n")])
        self.assertEqual(result, [FundingOutput(UTXO(TXID, 0, 10_000), 100, 3),
                                  FundingOutput(UTXO(TXID, 1, 20_000), 100, 3)])
        self.assertEqual(requests, [call(f"{API}/tx/{TXID}", timeout=10), call(f"{API}/blocks/tip/height", timeout=10)])

    def test_unconfirmed_selected_txid_does_not_query_the_tip(self) -> None:
        utxos = [{"txid": OTHER_TXID, "vout": 0, "value": 5_000}, {"txid": TXID, "vout": 0, "value": 10_000}]
        transaction = {"txid": TXID, "vout": [{"scriptpubkey": SCRIPT, "value": 10_000}],
                       "status": {"confirmed": False}}
        result, requests = self._inspect(utxos, [_response(transaction)], TXID.upper())
        self.assertEqual(result, [FundingOutput(UTXO(TXID, 0, 10_000), None, 0)])
        self.assertEqual(requests, [call(f"{API}/tx/{TXID}", timeout=10)])

    def test_empty_address_and_missing_requested_txid_have_distinct_outcomes(self) -> None:
        self.assertEqual(self._inspect([], []), ([], []))
        with self.assertRaisesRegex(UTXOProviderError, "No unspent output"):
            self._inspect([{"txid": OTHER_TXID, "vout": 0, "value": 10_000}], [], TXID)

    def test_rejects_funding_output_with_wrong_index_script_or_value(self) -> None:
        utxos = [{"txid": TXID, "vout": 0, "value": 10_000}]
        cases = ([], [{"scriptpubkey": "", "value": 10_000}], [{"scriptpubkey": SCRIPT, "value": 9_900}])
        for outputs in cases:
            with self.subTest(outputs=outputs), self.assertRaisesRegex(UTXOProviderError, "does not match"):
                transaction = {"txid": TXID, "vout": outputs, "status": {"confirmed": False}}
                self._inspect(utxos, [_response(transaction)])

    def test_rejects_inconsistent_or_invalid_confirmation_data(self) -> None:
        utxos = [{"txid": TXID, "vout": 0, "value": 10_000}]
        transaction = {"txid": TXID, "vout": [{"scriptpubkey": SCRIPT, "value": 10_000}],
                       "status": {"confirmed": True, "block_height": 100}}
        with self.assertRaisesRegex(UTXOProviderError, "tip precedes"):
            self._inspect(utxos, [_response(transaction), io.BytesIO(b"99")])
        with self.assertRaisesRegex(UTXOProviderError, "invalid chain tip"):
            self._inspect(utxos, [_response(transaction), io.BytesIO(b"unknown")])
        transaction["status"] = {"confirmed": True}
        with self.assertRaisesRegex(UTXOProviderError, "invalid block height"):
            self._inspect(utxos, [_response(transaction)])

    def test_invalid_txid_does_not_query_explorer(self) -> None:
        with patch("task2_multisig.funding.fetch_utxos") as fetch:
            with self.assertRaisesRegex(ValueError, "64 hexadecimal"):
                inspect_funding(ADDRESS, SCRIPT, "invalid")
        fetch.assert_not_called()
