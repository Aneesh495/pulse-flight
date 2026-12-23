"""Release validation must read every stored member's CRC, not only metadata."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZIP_STORED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_release


class ReleaseArchiveTests(unittest.TestCase):
    def test_corrupt_unread_native_member_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root)
            source = "a" * 40
            linux_binary = b"Linux fixture executable"
            mac_binary = b"Mac fixture executable bytes"
            linux_hash = hashlib.sha256(linux_binary).hexdigest()
            browser_source = b"fixture web"
            (directory / "web").mkdir()
            (directory / "web/index.html").write_bytes(browser_source)

            contents = {
                "pulse-flight-linux-x86_64.zip": {"pulse-flight": linux_binary},
                "pulse-flight-darwin-arm64.zip": {"pulse-flight": mac_binary},
                "pulse-flight-browser.zip": {"web/index.html": browser_source,
                                             "demo.json": json.dumps({"source": source})},
                "pulse-flight-evidence.zip": {
                    **{name: json.dumps({"source": source, "binary_sha256": linux_hash})
                       for name in ("arena/run.json", "demo/run.json", "timing-pilot/run.json")},
                    **{name: json.dumps({"source": source}) for name in
                       ("arena-verification.json", "browser-campaign-verification.json",
                        "timing-pilot-verification.json", "timing-pilot-negative.json")},
                },
            }
            for name, members in contents.items():
                with ZipFile(directory / name, "w", compression=ZIP_STORED) as archive:
                    archive.writestr("build-identity.json", json.dumps({"source": source}))
                    for path, data in members.items():
                        archive.writestr(path, data)

            def manifest():
                (directory / "SHA256SUMS").write_text("".join(
                    f"{hashlib.sha256((directory / name).read_bytes()).hexdigest()}  {name}\n"
                    for name in sorted(contents)))

            def fake_git(*args):
                return source if args == ("rev-parse", "HEAD") else "web/index.html"

            manifest()
            with patch.object(check_release, "git", fake_git), patch.object(check_release, "ROOT", directory):
                self.assertEqual(len(check_release.check(directory)["verified_archives"]), 4)
                path = directory / "pulse-flight-darwin-arm64.zip"
                original = path.read_bytes()
                for damaged in ({}, {"pulse-flight": b""}):
                    with ZipFile(path, "w", compression=ZIP_STORED) as archive:
                        archive.writestr("build-identity.json", json.dumps({"source": source}))
                        for member, data in damaged.items():
                            archive.writestr(member, data)
                    manifest()
                    with self.assertRaisesRegex(ValueError, "missing or empty native executable"):
                        check_release.check(directory)
                path.write_bytes(original)
                data = bytearray(path.read_bytes())
                data[data.index(mac_binary)] ^= 1
                path.write_bytes(data)
                manifest()
                with self.assertRaisesRegex(ValueError, "corrupt archive member.*pulse-flight"):
                    check_release.check(directory)
