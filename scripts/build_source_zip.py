"""Build and verify a deterministic source ZIP; preserve all local runtime data."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from _release import MANIFEST_NAME, ROOT, ReleaseError, require_files, source_files
from verify_release import check_archive


def archive_timestamp():
    epoch = os.environ.get("SOURCE_DATE_EPOCH")
    if epoch is None:
        try:
            result = subprocess.run(
                ["git", "-C", str(ROOT), "log", "-1", "--format=%ct"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, check=False,
            )
            epoch = result.stdout.strip() if result.returncode == 0 else "315532800"
        except FileNotFoundError:
            epoch = "315532800"
    try:
        # DOS timestamps cover 1980-2107, at two-second resolution.
        moment = datetime.fromtimestamp(max(315532800, min(int(epoch), 4354819198)), timezone.utc)
    except (ValueError, OverflowError) as exc:
        raise ReleaseError("SOURCE_DATE_EPOCH must be an integer timestamp.") from exc
    return (moment.year, moment.month, moment.day, moment.hour, moment.minute, moment.second // 2 * 2)


def add_file(archive, name, data, timestamp):
    info = ZipInfo(name, date_time=timestamp)
    info.create_system = 3
    info.external_attr = 0o100644 << 16
    info.compress_type = ZIP_DEFLATED
    archive.writestr(info, data, compresslevel=9)


def build(output, extra=(), use_source=False):
    output = output.resolve()
    output_directory = (ROOT / "outputs").resolve()
    if not output_directory.is_relative_to(ROOT.resolve()) or not output.is_relative_to(output_directory) or output.suffix.lower() != ".zip":
        raise ReleaseError("Archive output must be a .zip inside this checkout's outputs directory.")
    names = source_files(prefer_tracked=not use_source)
    require_files(names, extra)
    timestamp = archive_timestamp()
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_suffix(".zip.tmp")
    try:
        manifest = []
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED, compresslevel=9) as archive:
            for name in names:
                data = (ROOT / name).read_bytes()
                add_file(archive, name, data, timestamp)
                manifest.append(f"{sha256(data).hexdigest()}  {name}")
            add_file(archive, MANIFEST_NAME, ("\n".join(manifest) + "\n").encode("utf-8"), timestamp)
        check_archive(temporary, extra)
        temporary.replace(output)
    finally:
        if temporary.exists():
            temporary.unlink()
    digest = sha256(output.read_bytes()).hexdigest()
    checksum = output.with_suffix(".zip.sha256")
    checksum.write_text(f"{digest}  {output.name}\n", encoding="ascii", newline="\n")
    return names, checksum


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "InkSpace-source.zip")
    parser.add_argument("--source", action="store_true", help="use source allowlist instead of the Git index file list")
    parser.add_argument("--require", action="append", default=[], metavar="RELATIVE_PATH", help="require an additional document or screenshot")
    args = parser.parse_args()
    try:
        names, checksum = build(args.output, args.require, args.source)
        print(f"PASS: built and verified {len(names)} source files: {args.output.resolve()}")
        print(f"SHA256: {checksum}")
        return 0
    except (OSError, UnicodeError, ReleaseError) as exc:
        print(f"Source archive build failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
