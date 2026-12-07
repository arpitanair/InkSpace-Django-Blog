"""Create a local development .env with a unique key, preserving existing files."""
import os
from pathlib import Path
import secrets


def main():
    root = Path(__file__).resolve().parent.parent
    template = (root / ".env.example").read_text(encoding="utf-8")
    content = template.replace(
        "replace-with-a-random-value-of-at-least-50-characters", secrets.token_urlsafe(64)
    )
    try:
        descriptor = os.open(root / ".env", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        print("Existing .env preserved.")
        return
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        stream.write(content)
    print("Created .env with a unique local secret. Review settings before deployment.")


if __name__ == "__main__":
    main()
