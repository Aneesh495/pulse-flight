"""Check downloaded preview bytes and bind executable, browser, and evidence to the tag."""
import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
import sys
from zipfile import BadZipFile, ZipFile

from evidence import ROOT, demand, git, hashfile

ARCHIVES = {
    "pulse-flight-browser.zip",
    "pulse-flight-darwin-arm64.zip",
    "pulse-flight-evidence.zip",
    "pulse-flight-linux-x86_64.zip",
}


def check(directory):
    source = git("rev-parse", "HEAD")
    manifest_path = directory / "SHA256SUMS"
    hashfile(manifest_path, 4096)
    rows = manifest_path.read_text().splitlines()
    checks = {}
    for row in rows:
        fields = row.split("  ")
        demand(len(fields) == 2 and re.fullmatch("[0-9a-f]{64}", fields[0]), "invalid release manifest line")
        checksum, name = fields
        demand(name in ARCHIVES and name not in checks, f"unexpected release member: {name}")
        checks[name] = checksum
    demand(set(checks) == ARCHIVES, "incomplete release manifest")
    for name, expected in checks.items():
        demand(hashfile(directory / name) == expected, f"archive checksum mismatch: {name}")

    linux_hash = None
    for name in sorted(ARCHIVES, key=lambda name: name.endswith("evidence.zip")):
        with ZipFile(directory / name) as archive:
            demand(len(set(archive.namelist())) == len(archive.namelist()), f"duplicate archive member in {name}")
            corrupt = archive.testzip()
            demand(corrupt is None, f"corrupt archive member in {name}: {corrupt}")
            identity = json.loads(archive.read("build-identity.json"))
            demand(identity["source"] == source, f"archive source mismatch: {name}")
            if name in ("pulse-flight-linux-x86_64.zip", "pulse-flight-darwin-arm64.zip"):
                demand("pulse-flight" in archive.namelist()
                       and not archive.getinfo("pulse-flight").is_dir()
                       and archive.getinfo("pulse-flight").file_size > 0,
                       f"missing or empty native executable: {name}")
            if name == "pulse-flight-linux-x86_64.zip":
                with archive.open("pulse-flight") as binary:
                    linux_hash = file_digest(binary, "sha256").hexdigest()
            elif name == "pulse-flight-browser.zip":
                expected = set(git("ls-files", "web").splitlines())
                entries = {member for member in archive.namelist() if member.startswith("web/")}
                demand(entries == expected, "browser source file set mismatch")
                for member in sorted(entries):
                    demand(archive.read(member) == (ROOT / member).read_bytes(), f"browser source mismatch: {member}")
                demand(json.loads(archive.read("demo.json"))["source"] == source, "wrong browser demo source")
            elif name == "pulse-flight-evidence.zip":
                for member in ("arena/run.json", "demo/run.json", "timing-pilot/run.json"):
                    run = json.loads(archive.read(member))
                    demand(run["source"] == source and linux_hash and run["binary_sha256"] == linux_hash,
                           f"published Linux executable does not match {member}")
                for member in ("arena-verification.json", "browser-campaign-verification.json",
                               "timing-pilot-verification.json", "timing-pilot-negative.json"):
                    record = json.loads(archive.read(member))
                    demand(record["source"] == source, f"wrong verification source: {member}")
    return {"source": source, "verified_archives": sorted(checks), "linux_executable_sha256": linux_hash}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    try:
        print(json.dumps(check(parser.parse_args().directory), sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError, BadZipFile) as exc:
        sys.exit(f"Release rejected: {exc}")
