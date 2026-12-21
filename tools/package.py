"""Package tested artifacts from an exact clean checkout."""
import argparse
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import zipfile

from evidence import ROOT, demand, git, hashfile, staged, write


def zarchive(path, files):
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for source, name in files:
            archive.write(source, name)


def files_under(root, prefix):
    return [(p, prefix + "/" + p.relative_to(root).as_posix()) for p in sorted(root.rglob("*"))
            if p.is_file() and not p.is_symlink()]


def prepare(kind, destination, browser_result):
    source = git("rev-parse", "HEAD")
    demand(not git("status", "--porcelain"), "package requires clean tracked source")
    with staged(destination) as stage:
        work = stage / ".work"
        work.mkdir()
        hardware = platform.uname()
        write(work / "build-identity.json", {
            "source": source, "system": hardware.system, "system_release": hardware.release,
            "machine": hardware.machine, "python": platform.python_version(),
            "compiler": subprocess.check_output(["cc", "--version"], text=True).splitlines()[0],
        })
        if kind in ("all", "native"):
            name = platform.system().lower() + "-" + platform.machine().lower()
            binary = ROOT / "build/pulse-flight"
            subprocess.run([binary, "run", "42", "384", "2", "110", "7", "avoid", "delayed"],
                           check=True, stdout=subprocess.DEVNULL, timeout=20)
            zarchive(stage / f"pulse-flight-{name}.zip", [
                (binary, "pulse-flight"), (ROOT / "README.md", "README.md"),
                (work / "build-identity.json", "build-identity.json"),
            ])
        if kind in ("all", "offline"):
            zarchive(stage / "pulse-flight-browser.zip", [
                *files_under(ROOT / "web", "web"),
                (ROOT / "README.md", "README.md"), (ROOT / "docs/DOMAIN.md", "DOMAIN.md"),
                (ROOT / "build/demo/demo.json", "demo.json"), (work / "build-identity.json", "build-identity.json"),
            ])
        if kind == "evidence":
            demand(browser_result and browser_result.is_dir(), "captured browser evidence required")
            sources = [
                (work / "build-identity.json", "build-identity.json"),
                (ROOT / "build/viability.json", "viability.json"),
                (ROOT / "build/tactics.json", "tactics.json"),
                (ROOT / "build/arena-verification.json", "arena-verification.json"),
                (ROOT / "build/acceptance-tests.log", "acceptance-tests.log"),
                (ROOT / "build/timing-pilot-verification.json", "timing-pilot-verification.json"),
                (ROOT / "build/timing-pilot-verifier.log", "timing-pilot-verifier.log"),
                (ROOT / "build/timing-pilot-negative.json", "timing-pilot-negative.json"),
                (ROOT / "build/browser-campaign-verification.json", "browser-campaign-verification.json"),
                *files_under(ROOT / "build/soak-pilot", "timing-pilot"),
                *files_under(ROOT / "evidence/arena", "arena"),
                *files_under(ROOT / "build/demo", "demo"),
                *files_under(browser_result, "browser"),
            ]
            zarchive(stage / "pulse-flight-evidence.zip", sources)
        shutil.rmtree(work)


def release_manifest(directory):
    assets = sorted(directory.glob("pulse-flight-*.zip"))
    demand(assets, "missing package assets")
    (directory / "SHA256SUMS").write_text("".join(f"{hashfile(p)}  {p.name}\n" for p in assets))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("native", "offline", "evidence", "all", "manifest"), default="all", nargs="?")
    parser.add_argument("directory", type=Path, nargs="?", default=ROOT / "dist")
    parser.add_argument("--browser-result", type=Path)
    args = parser.parse_args()
    if args.kind == "manifest":
        try:
            release_manifest(args.directory)
        except (OSError, ValueError) as error:
            print(f"package: {error}", file=sys.stderr)
            return 1
    else:
        prepare(args.kind, args.directory, args.browser_result)
        print(f"Packaged {args.kind} in {args.directory}")


if __name__ == "__main__":
    sys.exit(main())
