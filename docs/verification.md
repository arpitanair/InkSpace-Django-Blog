# Verification record

**Project:** InkSpace — Django Blog Platform  
**Author:** Arpita Nair  
**Validation date:** 7 December 2026  
**Release target:** `v1.0.0`

This record distinguishes measured local results from GitHub Actions results. The existing Django application has been preserved; publication changes add documentation, licensing, CI and source-release tooling.

## Application tests

The full existing suite was rerun using Python 3.14.6, Django 5.2.20 and the versions in `requirements-lock.txt`.

```text
python -m coverage run manage.py test --verbosity 1
Ran 130 tests in 14.547s
OK

python -m coverage report
TOTAL 560 statements, 21 missed, 96% coverage
```

Coverage measures `blog` and `config`, excluding migrations, test files and ASGI/WSGI entry points, as declared in [`.coveragerc`](../.coveragerc). The measured statement ratio is 539/560 (96.25%), rounded to 96% by Coverage.py. A coverage percentage describes exercised statements; it does not prove the absence of defects.

The suite includes authentication, password/form validation, CRUD and ownership, private drafts and future-dated posts, search/category intersections, deterministic pagination, comment moderation, CSRF enforcement/recovery, escaping, slug collisions, URL resolution, public author profiles, validated image uploads and private media, response security headers and error handling during a database failure. Its production integration test collects assets into a temporary directory and actually fetches the emitted fingerprinted files through WhiteNoise with hashed-only retention.

## Dependencies and migrations

The repository includes both migration files:

- `blog/migrations/0001_initial.py`
- `blog/migrations/0002_post_cover_image.py`

`requirements.txt` declares supported dependency ranges; `requirements-lock.txt` records the exact versions used for installation. Python 3.11+ is the project requirement. Local verification uses Python 3.14; the CI matrix runs Python 3.11 and 3.14 on Ubuntu.

## Actual screenshots

Screenshots were captured from the running Django application, using the original seeded fictional articles and a disposable fictional writer account for the dashboard/editor. The screenshot account and its temporary stories were removed after capture. No real account details, email addresses, passwords, admin pages or private user content appear in the images.

| File | Actual captured page |
| --- | --- |
| `screenshots/home-desktop.jpg` | Public editorial homepage |
| `screenshots/article-desktop.jpg` | Published seeded article |
| `screenshots/dashboard-desktop.jpg` | Fictional writer workspace with published/draft examples |
| `screenshots/editor-desktop.jpg` | Fictional writer editing a draft |
| `screenshots/home-mobile.jpg` | Responsive public homepage |

The browser viewport settings used were 1440×1000 and 390×844. Captured JPEG dimensions differ slightly because the browser excludes its scrollbars/chrome. These are screenshots, not generated mockups. Keyboard focus, labels and reduced-motion styling are implemented; no formal WCAG conformance claim is made.

## Source release checks

The release tooling validates the source allowlist, required files, migration/dependency presence, ZIP integrity and per-file SHA-256 manifest. The secret scanner reports filenames and rule names without printing credential values, and checks local dotenv secrets against the selected source bytes in memory. Synthetic test passwords are test fixtures, not application credentials.

The source archive excludes virtual environments, local dotenv files, SQLite databases, uploaded media, generated static files, scratch work, coverage output, editor caches and Git metadata. It retains `.env.example`, source assets, actual documentation screenshots and the Bootstrap MIT license.

Independent extraction/install validation and remote CI were executed separately from the working-checkout tests, as recorded below.

## Fresh installation

The source ZIP was extracted into a new, empty directory and its documented Windows `scripts/setup.ps1` was executed. It created a separate virtual environment with `include-system-site-packages = false`, installed all nine exact lock entries, generated a new local secret, applied all migrations, seeded the demo and collected production static assets successfully. The existing development environment, database and dotenv file were not copied.

The extracted installation then passed:

| Check | Measured result |
| --- | --- |
| `python -m pip check` | No broken requirements |
| `python manage.py makemigrations --check --dry-run` | No migration changes |
| `python manage.py migrate --check` | All migrations applied |
| `python scripts/test_release_tools.py` | 8 tests passed |
| `python -m coverage run manage.py test --verbosity 1` | 130 tests passed in 14.745 seconds |
| `python -m coverage report` | 539/560 statements; 96% rounded coverage |

The packaging tests include unsafe ZIP paths, symlinks, forbidden runtime/credential files, synthetic secret detection without value disclosure, source allowlist pruning and dependency-lock validation. They are separate from the 130 Django tests and are not included in the application coverage percentage.

## GitHub Actions

The workflow is [`.github/workflows/tests.yml`](../.github/workflows/tests.yml). It uses pinned official action commits, read-only repository permissions, generated per-run secrets, two Python versions, dependency/migration/deployment checks, release-tool tests, a source credential scan, the full Django suite and a 90% coverage floor. The [first published-source workflow run](https://github.com/arpitanair/InkSpace-Django-Blog/actions/runs/47767935688) completed successfully. The live workflow badge and [Actions page](https://github.com/arpitanair/InkSpace-Django-Blog/actions/workflows/tests.yml) report subsequent runs and current status.

## Specification preservation

The original presentation, `Complete_Django_Framework_with_End_to_End_Blog_Project.pptx`, slides 104–139, guided the application. Publication preserves its implemented capstone and extension features: models, migration lifecycle, admin, authentication, full author-owned CRUD, private drafts, search, categories, pagination, moderated authenticated comments, uploaded covers, author workspaces, public author profiles and tests. The original inconsistencies in authentication namespaces, route ordering, draft redirects and comment authentication were corrected during implementation.
