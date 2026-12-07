"""Scan source or the Git index without ever printing credential values.

Usage: python scripts/scan_secrets.py --staged
       python scripts/scan_secrets.py --source
Default: scan the working copies of tracked files (source allowlist before Git exists).
This is a focused credential detector, not a guarantee that every possible secret is found.
"""
import argparse
from dataclasses import dataclass
import re
import subprocess
import sys

from _release import ROOT, ReleaseError, forbidden_path, git_files, source_files


PATTERNS = {
    "private-key": re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"),
    "aws-access-key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "github-token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{20,255}|github_pat_[A-Za-z0-9_]{50,255})\b"),
    "openai-api-key": re.compile(r"\bsk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}\b"),
    "google-api-key": re.compile(r"\bAIza[A-Za-z0-9_-]{35}\b"),
    "slack-token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"),
    "aws-secret-assignment": re.compile(r"(?i)\baws_(?:secret_access_key|session_token)\s*[=:]\s*['\"]?[A-Za-z0-9/+=]{30,}"),
    "embedded-django-secret": re.compile(r"\b(?:DJANGO_)?SECRET_KEY\s*=\s*['\"][^'\"\r\n]{30,}['\"]"),
}


@dataclass(frozen=True, order=True)
class Finding:
    path: str
    line: int
    rule: str


def local_secrets(root=ROOT):
    """Compare the local secret to source in memory, without displaying it."""
    dotenv = root / ".env"
    if not dotenv.is_file():
        return []
    values = []
    for line in dotenv.read_text(encoding="utf-8-sig").splitlines():
        match = re.match(r"\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$", line)
        if not match or not re.search(r"SECRET|TOKEN|PASSWORD|API_KEY", match[1], re.I):
            continue
        value = match[2].strip("'\"")
        if len(value) >= 20 and not value.startswith(("replace-", "<", "${")):
            values.append(value.encode("utf-8"))
    return values


def scan_blob(name, data, secrets=()):
    findings = []
    if forbidden_path(name):
        findings.append(Finding(name, 1, "forbidden-runtime-or-credential-file"))
    for secret in secrets:
        position = data.find(secret)
        if position >= 0:
            findings.append(Finding(name, data[:position].count(b"\n") + 1, "local-environment-secret"))
    if b"\0" in data:
        return findings
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return findings
    for number, line in enumerate(text.splitlines(), start=1):
        for rule, pattern in PATTERNS.items():
            if pattern.search(line):
                findings.append(Finding(name, number, rule))
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--staged", action="store_true", help="scan every indexed Git blob, including staged content")
    mode.add_argument("--source", action="store_true", help="scan the source allowlist without requiring Git")
    args = parser.parse_args()
    try:
        names = source_files() if args.source else git_files()
        if names is None:
            if args.staged:
                raise ReleaseError("--staged requires an initialized Git repository.")
            names = source_files()
        secrets = local_secrets()
        findings = []
        for name in names:
            if args.staged:
                result = subprocess.run(
                    ["git", "-C", str(ROOT), "show", f":{name}"],
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False,
                )
                if result.returncode:
                    raise ReleaseError(f"Cannot read staged file: {name}")
                data = result.stdout
            else:
                path = ROOT / name
                if path.is_symlink() or not path.is_file():
                    raise ReleaseError(f"Tracked file missing or linked: {name}")
                data = path.read_bytes()
            findings.extend(scan_blob(name, data, secrets))
        for finding in sorted(set(findings)):
            print(f"{finding.path}:{finding.line}: {finding.rule}")
        if findings:
            print(f"FAILED: {len(set(findings))} credential or publication-policy finding(s). No values displayed.")
            return 1
        print(f"PASS: scanned {len(names)} {'indexed' if args.staged else 'source'} files; no detected secrets or forbidden runtime files.")
        return 0
    except (OSError, UnicodeError, ReleaseError) as exc:
        print(f"Secret scan could not complete: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
