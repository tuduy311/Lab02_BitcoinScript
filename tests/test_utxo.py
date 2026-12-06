import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from common.broadcast import (
    BroadcastError,
    broadcast_transaction,
    save_broadcast_txid,
)
from common.network import TESTNET4, get_network_config
from common.utxo import UTXO, UTXOProviderError, fetch_utxos


TXID = "a" * 64


class UTXOTests(unittest.TestCase):
    def test_selects_testnet4_and_builds_encoded_utxo_url(self) -> None:
        self.assertEqual(get_network_config(" TESTNET4 "), TESTNET4)
        self.assertEqual(
            TESTNET4.address_utxos_url("tb1qexample/path"),
            "https://mempool.space/testnet4/api/address/tb1qexample%2Fpath/utxo",
        )
        self.assertEqual(
            TESTNET4.broadcast_tx_url(),
            "https://mempool.space/testnet4/api/tx",
        )

    def test_rejects_other_networks_instead_of_silently_using_testnet4(self) -> None:
        with self.assertRaisesRegex(ValueError, "configured for Testnet4"):
            get_network_config("testnet")

    def test_parses_utxos_and_handles_empty_wallet(self) -> None:
        response_body = json.dumps(
            [{"txid": TXID, "vout": 2, "value": 12345, "status": {"confirmed": True}}]
        ).encode()
        with patch(
            "common.utxo.urllib.request.urlopen",
            return_value=io.BytesIO(response_body),
        ):
            result = fetch_utxos("tb1qexample")
        self.assertEqual(result, [UTXO(txid=TXID, vout=2, value_sat=12345)])

        with patch(
            "common.utxo.urllib.request.urlopen",
            return_value=io.BytesIO(b"[]"),
        ):
            self.assertEqual(fetch_utxos("tb1qexample"), [])

    def test_rejects_malformed_utxo_fields(self) -> None:
        invalid_payloads = [
            {"txid": "not-a-txid", "vout": 0, "value": 1},
            {"txid": TXID, "vout": -1, "value": 1},
            {"txid": TXID, "vout": 0, "value": 0},
            {"txid": TXID, "vout": True, "value": 1},
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with patch(
                    "common.utxo.urllib.request.urlopen",
                    return_value=io.BytesIO(json.dumps([payload]).encode()),
                ):
                    with self.assertRaises(UTXOProviderError):
                        fetch_utxos("tb1qexample")

    def test_reports_http_and_invalid_json_errors(self) -> None:
        http_error = urllib.error.HTTPError(
            url="https://mempool.space/testnet4/api/address/example/utxo",
            code=503,
            msg="Unavailable",
            hdrs=None,
            fp=None,
        )
        with patch("common.utxo.urllib.request.urlopen", side_effect=http_error):
            with self.assertRaisesRegex(UTXOProviderError, "HTTP 503"):
                fetch_utxos("tb1qexample")

        with patch(
            "common.utxo.urllib.request.urlopen",
            return_value=io.BytesIO(b"not-json"),
        ):
            with self.assertRaisesRegex(UTXOProviderError, "invalid JSON"):
                fetch_utxos("tb1qexample")

    def test_rejects_empty_address_and_nonpositive_timeout(self) -> None:
        with self.assertRaisesRegex(ValueError, "Address must not be empty"):
            fetch_utxos(" ")
        with self.assertRaisesRegex(ValueError, "Timeout must be greater than zero"):
            fetch_utxos("tb1qexample", timeout=0)


class BroadcastTests(unittest.TestCase):
    def test_posts_raw_transaction_and_returns_txid(self) -> None:
        txid = "A" * 64
        with patch(
            "common.broadcast.urllib.request.urlopen",
            return_value=io.BytesIO(txid.encode("ascii")),
        ) as urlopen:
            result = broadcast_transaction("00ff")

        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, TESTNET4.broadcast_tx_url())
        self.assertEqual(request.data, b"00ff")
        self.assertEqual(request.get_header("Content-type"), "text/plain")
        self.assertEqual(result, txid.lower())

    def test_rejects_invalid_input_and_explorer_response(self) -> None:
        with self.assertRaisesRegex(ValueError, "hexadecimal"):
            broadcast_transaction("not-hex")

        with patch(
            "common.broadcast.urllib.request.urlopen",
            return_value=io.BytesIO(b"not-a-txid"),
        ):
            with self.assertRaisesRegex(BroadcastError, "invalid transaction ID"):
                broadcast_transaction("00")

    def test_saves_broadcast_txid_without_private_data(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            txid_file = Path(temp_dir) / "broadcast_txids.txt"
            save_broadcast_txid("A" * 64, txid_file)
            save_broadcast_txid("B" * 64, txid_file)

            self.assertEqual(
                txid_file.read_text(encoding="ascii"),
                f"{'a' * 64}\n{'b' * 64}\n",
            )

    def test_reports_http_and_connection_errors(self) -> None:
        http_error = urllib.error.HTTPError(
            url=TESTNET4.broadcast_tx_url(),
            code=400,
            msg="Bad Request",
            hdrs=None,
            fp=None,
        )
        with patch("common.broadcast.urllib.request.urlopen", side_effect=http_error):
            with self.assertRaisesRegex(BroadcastError, "HTTP 400"):
                broadcast_transaction("00")

        with patch(
            "common.broadcast.urllib.request.urlopen",
            side_effect=urllib.error.URLError("offline"),
        ):
            with self.assertRaisesRegex(BroadcastError, "Could not broadcast"):
                broadcast_transaction("00")


if __name__ == "__main__":
    unittest.main()
