import unittest

import bitcoin
from bitcoin.core import (
    CMutableTransaction,
    CMutableTxIn,
    CMutableTxOut,
    COutPoint,
    CTransaction,
    Hash160,
)
from bitcoin.core.script import (
    OP_0,
    OP_2,
    OP_CHECKMULTISIG,
    OP_EQUAL,
    OP_HASH160,
    SIGHASH_ALL,
    CScript,
    SignatureHash,
)
from bitcoin.core.scripteval import (
    SCRIPT_VERIFY_CLEANSTACK,
    SCRIPT_VERIFY_P2SH,
    SCRIPT_VERIFY_SIGPUSHONLY,
    ArgumentsInvalidError,
    EvalScriptError,
    VerifyScript,
    VerifyScriptError,
)
from bitcoin.wallet import P2PKHBitcoinAddress

from task1_p2pkh.generate_wallet import configure_testnet_encoding, generate_private_key
from task2_multisig.create_multisig import (
    build_multisig_redeem_script,
    derive_p2sh_multisig,
)

VERIFY_FLAGS = (
    SCRIPT_VERIFY_P2SH,
    SCRIPT_VERIFY_SIGPUSHONLY,
    SCRIPT_VERIFY_CLEANSTACK,
)


class Multisig2Of2Tests(unittest.TestCase):
    def setUp(self) -> None:
        previous_chain = bitcoin.params.NAME
        self.addCleanup(bitcoin.SelectParams, previous_chain)
        configure_testnet_encoding()

        self.key1 = generate_private_key()
        self.key2 = generate_private_key()
        self.stranger_key = generate_private_key()
        self.details = derive_p2sh_multisig(self.key1.pub, self.key2.pub)

        self.funding_tx = CMutableTransaction(
            [CMutableTxIn(COutPoint(bytes.fromhex("22" * 32), 0))],
            [CMutableTxOut(50_000, self.details.script_pubkey)],
        )
        destination = P2PKHBitcoinAddress.from_pubkey(generate_private_key().pub)
        self.spending_tx = CMutableTransaction(
            [CMutableTxIn(COutPoint(self.funding_tx.GetTxid(), 0))],
            [CMutableTxOut(49_000, destination.to_scriptPubKey())],
        )
        sighash = SignatureHash(self.details.redeem_script, self.spending_tx, 0, SIGHASH_ALL)
        self.sig1 = self.key1.sign(sighash) + bytes([SIGHASH_ALL])
        self.sig2 = self.key2.sign(sighash) + bytes([SIGHASH_ALL])
        self.sig_stranger = self.stranger_key.sign(sighash) + bytes([SIGHASH_ALL])

    def _verify(self, script_sig: CScript) -> None:
        self.spending_tx.vin[0].scriptSig = script_sig
        VerifyScript(
            self.spending_tx.vin[0].scriptSig,
            self.details.script_pubkey,
            CTransaction.from_tx(self.spending_tx),
            0,
            flags=VERIFY_FLAGS,
        )

    def test_redeem_script_and_p2sh_address_are_deterministic_and_match_hash(self) -> None:
        """T07: RedeemScript 2-of-2 and P2SH script hash match testnet rules."""
        expected_redeem = CScript(
            [OP_2, self.key1.pub, self.key2.pub, OP_2, OP_CHECKMULTISIG]
        )
        self.assertEqual(self.details.redeem_script, expected_redeem)
        self.assertEqual(self.details.script_hash, Hash160(expected_redeem))
        self.assertEqual(bytes(self.details.address), self.details.script_hash)
        self.assertEqual(self.details.address.nVersion, 196)
        self.assertTrue(str(self.details.address).startswith("2"))
        self.assertEqual(
            self.details.script_pubkey,
            CScript([OP_HASH160, self.details.script_hash, OP_EQUAL]),
        )

        # Reproducible from the same two public keys
        reproduced = derive_p2sh_multisig(self.key1.pub, self.key2.pub)
        self.assertEqual(reproduced, self.details)

        with self.assertRaisesRegex(ValueError, "distinct"):
            build_multisig_redeem_script(self.key1.pub, self.key1.pub)
        with self.assertRaisesRegex(ValueError, "33-byte compressed"):
            build_multisig_redeem_script(b"\x02" * 10, self.key2.pub)

    def test_valid_two_signatures_in_order_passes(self) -> None:
        """T08: Two valid signatures in matching pubkey order pass VerifyScript."""
        script_sig = CScript([OP_0, self.sig1, self.sig2, self.details.redeem_script])
        self._verify(script_sig)

    def test_single_signature_fails(self) -> None:
        """T09: Providing only one signature fails 2-of-2 multisig."""
        with self.assertRaises((VerifyScriptError, EvalScriptError)):
            self._verify(CScript([OP_0, self.sig1, self.details.redeem_script]))
        with self.assertRaises((VerifyScriptError, EvalScriptError)):
            self._verify(CScript([OP_0, self.sig2, self.details.redeem_script]))

    def test_stranger_key_signature_fails(self) -> None:
        """T10: Replacing a valid signature with a third key's signature fails."""
        with self.assertRaises((VerifyScriptError, EvalScriptError)):
            self._verify(
                CScript([OP_0, self.sig1, self.sig_stranger, self.details.redeem_script])
            )

    def test_swapped_signature_order_fails(self) -> None:
        """T11: Swapping sig1 and sig2 order fails OP_CHECKMULTISIG."""
        with self.assertRaises((VerifyScriptError, EvalScriptError)):
            self._verify(
                CScript([OP_0, self.sig2, self.sig1, self.details.redeem_script])
            )

    def test_missing_op_0_dummy_fails(self) -> None:
        """T12: Omitting OP_0 dummy element from scriptSig fails OP_CHECKMULTISIG."""
        with self.assertRaisesRegex(ArgumentsInvalidError, "missing dummy value"):
            self._verify(
                CScript([self.sig1, self.sig2, self.details.redeem_script])
            )


if __name__ == "__main__":
    unittest.main()
