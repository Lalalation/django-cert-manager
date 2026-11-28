from django.test import SimpleTestCase

from common.crypto import decrypt, encrypt, mask


class CryptoTest(SimpleTestCase):
    def test_encrypt_decrypt_roundtrip(self):
        plain = "P@ssw0rd-中文-123"
        token = encrypt(plain)
        self.assertNotIn(plain, token)
        self.assertEqual(decrypt(token), plain)

    def test_decrypt_invalid_token_raises(self):
        with self.assertRaises(ValueError):
            decrypt("not-a-valid-token")

    def test_mask_only_reveals_tail(self):
        self.assertEqual(mask("abcdefgh"), "****efgh")
        self.assertEqual(mask(""), "")
        self.assertEqual(mask("ab"), "**")
