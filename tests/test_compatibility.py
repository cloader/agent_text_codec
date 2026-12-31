"""Exercise the public CLI with every archive signature and historical samples."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "agent_codec.py"
SAMPLES = ROOT / "samples"


class Compatibility(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)

    def cli(self, *args, fail=False):
        result = subprocess.run([sys.executable, "-B", CLI, *args],
                                cwd=self.work, capture_output=True, text=True)
        self.assertEqual(result.returncode == 0, not fail, result.stderr)
        return result.stdout

    def restore(self, source, archive, version, magic):
        # Never depend on an extension or the caller's working directory.
        raw = source.read_bytes()
        info = json.loads(self.cli("inspect", archive))
        self.assertEqual((info["version"], info["magic"]), (version, magic))
        self.assertEqual(info["sha256"], hashlib.sha256(raw).hexdigest())
        if magic != "K5LP":
            self.assertEqual(info["source_bytes"], len(raw))
        self.assertEqual(sum(info["parts_bytes"].values()), archive.stat().st_size)
        out = self.work / "decoded.txt"
        self.cli("decompress", archive, out)
        self.assertEqual(out.read_bytes(), raw)
        self.cli("decompress", archive, out, fail=True)
        self.assertEqual(out.read_bytes(), raw)
        out.unlink()

    def test_signatures(self):
        short = "春眠不觉晓。\r\n江南好。\n"
        cases = [
            ("KPA1", "KPA1", short.encode()),
            ("KPA2", "KPA2", short.encode("gb18030")),
            ("KPB2", "KPB2", short.encode()),
            ("KPA3", "KPA3", short.encode()),
            ("KPA3", "KPG3", short.encode("gb18030")),
            ("KPA4", "KPA4", short.encode()),
            ("KPA5", "K5LP", short.encode()),
            ("KPA5", "K5RT", (SAMPLES / "custom_demo.txt").read_bytes()),
            ("KPA5", "K5MC", (short * 2000).encode()),
            ("KPA5", "KPA5", (short * 16000).encode()),
        ]
        for version, magic, raw in cases:
            with self.subTest(version=version, magic=magic):
                source = self.work / "source file.txt"
                source.write_bytes(raw)
                archive = self.work / (magic + ".unrelated")
                args = [] if version == "KPA5" else ["--format", version]
                self.cli("compress", source, archive, *args)
                self.cli("compress", source, archive, *args, fail=True)
                self.restore(source, archive, version, magic)

    def test_original_archives(self):
        for arc in sorted((SAMPLES / "archives/kpa1").glob("*.kpa")):
            self.restore(SAMPLES / (arc.stem + ".txt"), arc, "KPA1", "KPA1")

    def test_invalid(self):
        archive = self.work / "invalid"
        out = self.work / "out"
        for b in [b"", b"????", b"KPA5", b"K5LP"]:
            archive.write_bytes(b)
            self.cli("inspect", archive, fail=True)
            self.cli("decompress", archive, out, fail=True)
            self.assertFalse(out.exists())
        self.cli("compress", SAMPLES / "custom_demo.txt", out, "--format", "KPA2", "--profile", "page", fail=True)
        self.assertFalse(out.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
