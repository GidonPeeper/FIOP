"""The encrypted copy of your data (backend/vault.py): saving it no longer
works the key out again each time, and every vault ever written still opens."""

import base64
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend import vault


class VaultKeyTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        for p in (mock.patch.object(vault, "DATA_DIR", self.data),
                  mock.patch.object(vault, "VAULT", self.data / "vault.enc"),
                  mock.patch.object(vault, "_ITERATIONS", 1200),
                  mock.patch.object(vault, "_last_key", None),
                  mock.patch.dict(os.environ, {"DASHBOARD_SECRET": "a-made-up-secret-for-this-test-only", "DATA_KEY": ""})):
            p.start()
            self.addCleanup(p.stop)
        (self.data / "finances.json").write_text('{"loans": []}', encoding="utf-8")

    def derivations(self):
        """Counts how often a key is worked out (the slow part)."""
        from cryptography.hazmat.primitives.kdf import pbkdf2
        real = pbkdf2.PBKDF2HMAC.derive
        calls = []

        def counted(kdf, material):
            calls.append(1)
            return real(kdf, material)
        p = mock.patch.object(pbkdf2.PBKDF2HMAC, "derive", counted)
        p.start()
        self.addCleanup(p.stop)
        return calls

    def open_fresh(self) -> dict:
        """Open the vault as a newly started app would (no key kept)."""
        with mock.patch.object(vault, "_last_key", None):
            for name in vault.FILES:
                (self.data / name).unlink(missing_ok=True)
            return vault.unlock()

    def test_saving_again_does_not_work_the_key_out_again(self):
        """Before: every save ran all 600,000 rounds, seconds of a small host's processor."""
        calls = self.derivations()
        for i in range(5):
            (self.data / "finances.json").write_text(json.dumps({"loans": [], "n": i}), encoding="utf-8")
            vault.encrypt()
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.open_fresh()["unlocked"], ["finances.json"])
        self.assertEqual(json.loads((self.data / "finances.json").read_text(encoding="utf-8"))["n"], 4)

    def test_the_key_of_the_vault_opened_at_start_is_used_for_the_next_saves(self):
        vault.encrypt()
        salt = json.loads(vault.VAULT.read_text(encoding="utf-8"))["salt"]
        with mock.patch.object(vault, "_last_key", None):
            calls = self.derivations()
            (self.data / "finances.json").unlink()
            self.assertEqual(vault.unlock()["unlocked"], ["finances.json"])
            vault.encrypt()
            vault.encrypt()
            self.assertEqual(len(calls), 1)
            self.assertEqual(json.loads(vault.VAULT.read_text(encoding="utf-8"))["salt"], salt)

    def test_two_saves_of_the_same_data_still_look_different(self):
        vault.encrypt()
        first = json.loads(vault.VAULT.read_text(encoding="utf-8"))["files"]["finances.json"]
        vault.encrypt()
        self.assertNotEqual(json.loads(vault.VAULT.read_text(encoding="utf-8"))["files"]["finances.json"], first)

    def test_a_vault_written_by_an_older_version_still_opens(self):
        """Older versions used a new random salt for every save."""
        from cryptography.fernet import Fernet
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        vault.encrypt()                                              # a key for another salt is in use
        salt = os.urandom(16)
        key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=1200).derive(
            os.environ["DASHBOARD_SECRET"].encode())
        old = Fernet(base64.urlsafe_b64encode(key)).encrypt(b'{"loans": [{"name": "old"}]}')
        vault.VAULT.write_text(json.dumps({"salt": base64.b64encode(salt).decode(), "created": "2026-01-01 10:00",
                                           "files": {"finances.json": base64.b64encode(old).decode()}}), encoding="utf-8")
        (self.data / "finances.json").unlink()
        self.assertEqual(vault.unlock()["unlocked"], ["finances.json"])
        self.assertEqual(json.loads((self.data / "finances.json").read_text(encoding="utf-8"))["loans"][0]["name"], "old")

    def test_another_secret_never_gets_the_kept_key(self):
        vault.encrypt()
        with mock.patch.dict(os.environ, {"DASHBOARD_SECRET": "another-made-up-secret-entirely-000"}):
            (self.data / "finances.json").unlink()
            out = vault.unlock()
            self.assertEqual((out["unlocked"], out["error"]), ([], "InvalidToken"))
            (self.data / "finances.json").write_text("{}", encoding="utf-8")
            vault.encrypt()                                          # saved with the new secret
        self.assertEqual(self.open_fresh()["error"], "InvalidToken")     # the old secret cannot open it


if __name__ == "__main__":
    unittest.main()
