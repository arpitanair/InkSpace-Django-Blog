"""Validate source completeness or a portable source ZIP without extracting it."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import sys
from zipfile import BadZipFile, ZipFile

from _release import MANIFEST_NAME, ROOT, ReleaseError, allowed_source_path, require_files, safe_member, source_files
from scan_secrets import local_secrets, scan_blob


def check_dependency_files(read_file):
    ranges = read_file("requirements.txt").decode("utf-8-sig")
    lock = read_file("requirements-lock.txt").decode("utf-8-sig")
    pins = {}
    for line in lock.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"([A-Za-z0-9_.-]+)==([^\s;#]+)", line.strip())
        if not match:
            raise ReleaseError("requirements-lock.txt must contain exact, ordinary package pins.")
        pins[match[1].lower().replace("_", "-")] = match[2]
    if not pins.get("django", "").startswith("5.2."):
        raise ReleaseError("The dependency lock must pin Django 5.2 LTS.")
    for line in ranges.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.match(r"([A-Za-z0-9_.-]+)", line.strip())
        if not match or match[1].lower().replace("_", "-") not in pins:
            raise ReleaseError("Every direct requirements.txt package must have an exact lock entry.")


def check_source(extra=()):
    names = source_files()
    require_files(names, extra)
    check_dependency_files(lambda name: (ROOT / name).read_bytes())
    secrets = local_secrets()
    findings = [finding for name in names for finding in scan_blob(name, (ROOT / name).read_bytes(), secrets)]
    if findings:
        first = findings[0]
        raise ReleaseError(f"Secret/policy finding: {first.path}:{first.line}: {first.rule}")
    return len(names)


def check_archive(path, extra=()):
    with ZipFile(path) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if len(entries) > 5000 or sum(entry.file_size for entry in entries) > 250 * 1024 * 1024:
            raise ReleaseError("Archive exceeds the source release size limits.")
        if len(set(name.casefold() for name in names)) != len(names):
            raise ReleaseError("Archive contains duplicate or case-colliding names.")
        for entry in entries:
            if not safe_member(entry.filename) or entry.is_dir():
                raise ReleaseError(f"Unsafe or unexpected archive entry: {entry.filename}")
            if entry.filename != MANIFEST_NAME and not allowed_source_path(entry.filename):
                raise ReleaseError(f"Excluded file in source archive: {entry.filename}")
            if entry.file_size > 64 * 1024 * 1024 or (entry.external_attr >> 16) & 0o170000 == 0o120000:
                raise ReleaseError(f"Oversized or linked archive entry: {entry.filename}")
        require_files(names, extra)
        if MANIFEST_NAME not in names:
            raise ReleaseError("Archive is missing its internal SHA256 manifest.")
        bad_member = archive.testzip()
        if bad_member:
            raise ReleaseError(f"Archive CRC check failed: {bad_member}")
        manifest = {}
        for line in archive.read(MANIFEST_NAME).decode("utf-8").splitlines():
            digest, separator, name = line.partition("  ")
            if not separator or not re.fullmatch(r"[0-9a-f]{64}", digest) or name in manifest or not safe_member(name):
                raise ReleaseError("Invalid SHA256 manifest entry.")
            manifest[name] = digest
        if set(manifest) != set(names) - {MANIFEST_NAME}:
            raise ReleaseError("SHA256 manifest does not cover exactly the archived source files.")
        secrets = local_secrets()
        for name, digest in manifest.items():
            data = archive.read(name)
            if sha256(data).hexdigest() != digest:
                raise ReleaseError(f"SHA256 mismatch: {name}")
            findings = scan_blob(name, data, secrets)
            if findings:
                finding = findings[0]
                raise ReleaseError(f"Secret/policy finding: {finding.path}:{finding.line}: {finding.rule}")
        check_dependency_files(archive.read)
    return len(manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", nargs="?", type=Path, default=ROOT / "outputs" / "InkSpace-source.zip")
    parser.add_argument("--source-only", action="store_true", help="check source completeness and policy, without a ZIP")
    parser.add_argument("--require", action="append", default=[], metavar="RELATIVE_PATH", help="require an additional document or screenshot")
    args = parser.parse_args()
    try:
        count = check_source(args.require) if args.source_only else check_archive(args.archive, args.require)
        print(f"PASS: verified {count} source files, required structure, exact dependency lock and publication policy.")
        if not args.source_only:
            print("PASS: ZIP CRC, safe paths, complete SHA256 manifest and credential scan.")
        return 0
    except (OSError, UnicodeError, BadZipFile, ReleaseError) as exc:
        print(f"Release verification failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
