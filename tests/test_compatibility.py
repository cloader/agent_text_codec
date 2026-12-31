"""Check that the original KPA1 and KPA4 decoders restore identical sample bytes."""
import csv
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
NEW = ROOT / "kpa4"


class SampleCompatibility(unittest.TestCase):
    def test_versions(self):
        with (NEW / "comparison.csv").open(encoding="utf-8-sig", newline="") as handle:
            rows = {(r["file"], r["algorithm"]): r for r in csv.DictReader(handle)}
        for name in ("custom_demo", "journey_to_the_west_pg23962"):
            filename = name + ".txt"
            # The historical Git checkout normalized line endings in the novel.
            expected = (NEW / "public" / "inputs" / filename).read_bytes()
            legacy = (ROOT / "samples" / filename).read_bytes()
            self.assertEqual(legacy, expected.replace(b"\r\n", b"\n") if name.startswith("journey") else expected)
            cases = [
                ("KPA1", [ROOT / "agent_codec.py", "decompress"], ROOT / "samples" / (name + ".kpa")),
                ("KPA4", [NEW / "decode.py"], NEW / "public" / "archives" / (name + ".kpa4")),
            ]
            for version, decoder, archive in cases:
                with self.subTest(version=version, sample=name), tempfile.TemporaryDirectory() as work:
                    row = rows[filename, version]
                    self.assertEqual(hashlib.sha256(expected).hexdigest(), row["sha256"])
                    self.assertEqual(len(expected), int(row["original_bytes"]))
                    self.assertEqual(archive.stat().st_size, int(row["compressed_bytes"]))
                    output = Path(work) / "restored.txt"
                    subprocess.run([sys.executable, "-I", "-S", *decoder, archive, output],
                                   cwd=work, check=True, stdout=subprocess.DEVNULL)
                    self.assertEqual(output.read_bytes(), expected)


if __name__ == "__main__":
    unittest.main()
