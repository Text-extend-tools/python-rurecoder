import unittest

from rurecoder.cyrillic import Recoder


class TestRuRecoderMixed(unittest.TestCase):
    def test_fix_mixed_decodes_multiple_encodings_in_one_string(self):
        recoder = Recoder()
        part1 = "привет".encode("cp1251").decode("latin1")
        part2 = "мир".encode("koi8-r").decode("cp1251")
        mixed = f"{part1} {part2}"

        decoded = recoder.fix_mixed(mixed)
        self.assertEqual(decoded, "привет мир")

    def test_fix_single_encoding_still_works(self):
        recoder = Recoder()
        garbled = "привет".encode("cp1251").decode("latin1")
        self.assertEqual(recoder.fix(garbled), "привет")


if __name__ == "__main__":
    unittest.main()
