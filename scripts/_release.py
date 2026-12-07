"""Shared, standard-library-only policies for portable InkSpace source releases."""
from pathlib import Path, PurePosixPath
import os
import subprocess


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_NAME = "SOURCE-MANIFEST.sha256"
SOURCE_DIRECTORIES = {"blog", "config", "templates", "static", "scripts", "docs", ".github"}
SOURCE_ROOT_FILES = {
    "manage.py", "README.md", "requirements.txt", "requirements-lock.txt",
    ".gitignore", ".gitattributes", ".env.example", ".coveragerc",
    "LICENSE", "LICENSE.md", "LICENSE.txt", "CITATION.cff", "CHANGELOG.md",
    "SECURITY.md", "CONTRIBUTING.md", "pyproject.toml", "pytest.ini",
}
EXCLUDED_DIRECTORIES = {
    ".git", ".venv", "venv", "env", "__pycache__", "node_modules",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", ".tox", ".idea", ".vscode",
    ".aws", ".ssh", "media", "staticfiles", "work", "outputs", "htmlcov",
}
EXCLUDED_SUFFIXES = {
    ".pyc", ".pyo", ".pyd", ".sqlite", ".sqlite3", ".db", ".log",
    ".pem", ".key", ".p12", ".pfx", ".jks", ".zip", ".7z", ".whl",
}
EXCLUDED_FILENAMES = {
    ".coverage", "coverage.xml", "coverage.json", ".ds_store", "thumbs.db", "desktop.ini",
    "credentials", "credentials.json", "secrets.json", "id_rsa", "id_ed25519",
}
REQUIRED_FILES = {
    "manage.py", "README.md", "requirements.txt", "requirements-lock.txt",
    ".env.example", ".gitignore", ".github/workflows/tests.yml",
    "config/__init__.py", "config/settings.py", "config/urls.py", "config/wsgi.py", "config/asgi.py",
    "config/middleware.py", "config/views.py", "blog/__init__.py", "blog/apps.py",
    "blog/models.py", "blog/forms.py", "blog/views.py", "blog/urls.py",
    "blog/validators.py", "blog/admin.py", "blog/context_processors.py",
    "blog/migrations/__init__.py", "blog/migrations/0001_initial.py", "blog/migrations/0002_post_cover_image.py",
    "blog/management/__init__.py", "blog/management/commands/__init__.py",
    "blog/management/commands/seed_demo.py", "blog/tests/__init__.py",
    "templates/base.html", "templates/blog/home.html", "templates/blog/post_detail.html",
    "templates/blog/author_detail.html", "templates/blog/dashboard.html",
    "templates/blog/post_form.html", "templates/blog/post_confirm_delete.html",
    "templates/blog/partials/form_fields.html", "templates/blog/partials/pagination.html",
    "templates/blog/partials/post_card.html",
    "templates/registration/login.html", "templates/registration/register.html",
    "templates/403.html", "templates/404.html", "templates/500.html",
    "static/css/inkspace.css", "static/js/inkspace.js", "static/images/indigo.svg",
    "static/images/sage.svg", "static/images/sand.svg", "static/images/rose.svg", "static/images/favicon.svg",
    "static/vendor/bootstrap.min.css", "static/vendor/bootstrap.bundle.min.js",
    "static/vendor/BOOTSTRAP-LICENSE.txt", "scripts/setup.ps1", "scripts/run.ps1",
    "scripts/scan_secrets.py", "scripts/build_source_zip.py", "scripts/verify_release.py",
    "scripts/_release.py", "scripts/init_env.py", "scripts/test_release_tools.py",
    "LICENSE", "docs/verification.md",
    "docs/screenshots/home-desktop.jpg", "docs/screenshots/article-desktop.jpg",
    "docs/screenshots/dashboard-desktop.jpg", "docs/screenshots/editor-desktop.jpg",
    "docs/screenshots/home-mobile.jpg",
}


class ReleaseError(Exception):
    pass


def safe_member(name):
    """Accept only ordinary, unambiguous relative POSIX archive paths."""
    return (
        bool(name)
        and not name.startswith("/")
        and "\\" not in name
        and ":" not in name
        and not any(ord(character) < 32 for character in name)
        and all(part not in {"", ".", ".."} for part in name.split("/"))
    )


def forbidden_path(name):
    path = PurePosixPath(name)
    lower_parts = [part.lower() for part in path.parts]
    basename = path.name.lower()
    if not safe_member(name) or any(part in EXCLUDED_DIRECTORIES for part in lower_parts[:-1]):
        return True
    if basename.startswith(".env") and name != ".env.example":
        return True
    if basename in EXCLUDED_FILENAMES or path.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    if basename.startswith(("db.sqlite3-", ".coverage.", "service-account", "service_account")):
        return True
    return False


def allowed_source_path(name):
    if forbidden_path(name):
        return False
    parts = PurePosixPath(name).parts
    return (len(parts) == 1 and name in SOURCE_ROOT_FILES) or (len(parts) > 1 and parts[0] in SOURCE_DIRECTORIES)


def is_link(path):
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def git_files(root=ROOT):
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=False,
        )
    except FileNotFoundError:
        return None
    if result.returncode:
        return None
    return [name.decode("utf-8") for name in result.stdout.split(b"\0") if name]


def source_files(root=ROOT, prefer_tracked=False):
    """Select source, never runtime data; reject links rather than following them."""
    tracked = git_files(root) if prefer_tracked else None
    if tracked:
        blocked = [name for name in tracked if forbidden_path(name)]
        if blocked:
            raise ReleaseError("Forbidden tracked files: " + ", ".join(sorted(blocked)))
        names = [name for name in tracked if allowed_source_path(name)]
    else:
        names = []
        for directory, directories, filenames in os.walk(root, followlinks=False):
            relative = Path(directory).relative_to(root)
            directories[:] = sorted(
                name for name in directories
                if name.lower() not in EXCLUDED_DIRECTORIES
                and (relative != Path(".") or name in SOURCE_DIRECTORIES)
            )
            for name in directories:
                if is_link(Path(directory) / name):
                    raise ReleaseError(f"Source directory is a link: {(relative / name).as_posix()}")
            names.extend(
                (relative / name).as_posix() for name in sorted(filenames)
                if allowed_source_path((relative / name).as_posix())
            )
    for name in names:
        path = root / name
        linked = is_link(path) or any(is_link(parent) for parent in path.parents if root in parent.parents)
        if linked or not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
            raise ReleaseError(f"Source is missing, linked, or outside the checkout: {name}")
    if len({name.casefold() for name in names}) != len(names):
        raise ReleaseError("Source contains paths that collide on case-insensitive filesystems.")
    return sorted(names)


def require_files(names, extra=()):
    missing = (REQUIRED_FILES | set(extra)) - set(names)
    if missing:
        raise ReleaseError("Required source files missing: " + ", ".join(sorted(missing)))
