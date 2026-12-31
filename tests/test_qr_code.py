import hashlib
import re
import unittest

from sprechly import qr_code

LINK = "https://192.168.1.20:8484/login#code=12345678"
# Made with another encoder: qrencode -8 -m 0 -l M -t ASCII. One number is one row.
QRENCODE_ROWS = """
1fc31277f 104234841 175a5295d 175f2685d 175cf9b5d 105a06441 1fd55557f 001557a00 17c1cf07c 108e9a76d 1268f8516
010d9c25f 19e551e18 0c99a43eb 1edf319ca 0436a4aec 07e32d131 02bed2bed 1c5b64936 1b1972fff 09e844818 1119397ed
137286406 128dd789e 13d3cf1f3 0019da715 1fcd38754 105b1f11d 175b13dfb 175e24b1d 175ff18ec 104be4e94 1fdfac12a
"""
# The longest text of each version: length, mask, size, and the SHA-256 of the rows of qrencode.
QRENCODE_VERSIONS = (
    (14, 3, 21, "b73cd50727b75c9f9e6bd65916bc7d58d54a6ccc20a28e7723757c85c2fde27a"),
    (26, 3, 25, "af7067ac66a77cbae76d07c6aa86d12e6d6a4a0d03516d7151793d8c3fbcfd3f"),
    (42, 2, 29, "5cbe7cc3acf8408f63838417f5d6ad15c2e05315af99027a2dfee345b0b13bba"),
    (62, 3, 33, "0952076df66be597587da767cd6720ed463d566dd8e8a64adee1d07903336422"),
    (84, 2, 37, "5623094ffa8cd08b50933999275cccc16366a1c028b3d7a5c1aca0e5412104b7"),
    (106, 2, 41, "17b773aa1b3f050b96a3ffa6cae1c2bfd246f030a2389ce4a7b7419c5623318e"),
)


class QrCodeTests(unittest.TestCase):
    def test_error_correction_matches_the_example_of_the_standard(self):
        data = bytes.fromhex("10200C566180EC11EC11EC11EC11EC11")

        self.assertEqual(bytes(qr_code.error_correction(data, 10)).hex(), "a524d4c1ed36c7872c55")

    def test_format_bits_match_the_table_of_the_standard(self):
        self.assertEqual([format(qr_code.format_bits(mask), "015b") for mask in range(8)], [
            "101010000010010", "101000100100101", "101111001111100", "101101101001011",
            "100010111111001", "100000011001110", "100111110010111", "100101010100000",
        ])

    def test_codes_are_the_same_as_those_of_another_encoder(self):
        rows = [int("".join(map(str, row)), 2) for row in qr_code.qr_modules(LINK, mask=2)]
        self.assertEqual(rows, [int(row, 16) for row in QRENCODE_ROWS.split()])

        for length, mask, size, digest in QRENCODE_VERSIONS:
            with self.subTest(length=length):
                modules = qr_code.qr_modules((LINK * 3)[:length], mask=mask)
                text = "\n".join("".join(map(str, row)) for row in modules)
                self.assertEqual((len(modules), hashlib.sha256(text.encode()).hexdigest()), (size, digest))

    def test_the_mask_with_the_smallest_penalty_is_chosen(self):
        codes = [qr_code.qr_modules(LINK, mask=mask) for mask in range(8)]

        self.assertEqual(len({str(code) for code in codes}), 8)
        self.assertEqual(qr_code.qr_modules(LINK), min(codes, key=qr_code._penalty))

    def test_a_text_that_does_not_fit_is_refused(self):
        with self.assertRaisesRegex(ValueError, "too long"):
            qr_code.qr_modules("x" * 107)

    def test_the_path_draws_exactly_the_dark_modules(self):
        modules = qr_code.qr_modules(LINK)
        drawn = [[0] * len(modules) for _ in modules]
        path = qr_code.qr_path(modules)

        self.assertRegex(path, r"^(M\d+ \d+h\d+v1h-\d+z)+$")
        for column, row, width, back in re.findall(r"M(\d+) (\d+)h(\d+)v1h-(\d+)z", path):
            self.assertEqual(width, back)
            for offset in range(int(width)):
                drawn[int(row)][int(column) + offset] += 1
        self.assertEqual(drawn, modules)


if __name__ == "__main__":
    unittest.main()
