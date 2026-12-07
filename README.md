# InkSpace — Django Blog Platform

[![Tests](https://github.com/arpitanair/InkSpace-Django-Blog/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/arpitanair/InkSpace-Django-Blog/actions/workflows/tests.yml)
![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Django 5.2 LTS](https://img.shields.io/badge/Django-5.2_LTS-092E20?logo=django&logoColor=white)
![Bootstrap 5](https://img.shields.io/badge/Bootstrap-5-7952B3?logo=bootstrap&logoColor=white)
![SQLite](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)
![Local coverage 96%](https://img.shields.io/badge/Local_coverage-96%25-2F855A)
[![MIT license](https://img.shields.io/badge/License-MIT-2F855A)](LICENSE)

**A considered space for writing, discovery, and conversation.** InkSpace is a complete Django application with secure author accounts, private drafts, public author profiles, validated cover uploads, and moderated discussions. Its responsive editorial interface uses warm off-white surfaces, indigo accents, original illustrations, and locally hosted Bootstrap assets.

Created by [Arpita Nair](https://github.com/arpitanair) as an academic and portfolio project.

## Problem and objectives

A blog must make publishing straightforward while keeping unfinished work private and conversations accountable. InkSpace implements those boundaries consistently across article pages, search results, author profiles, uploaded images, and editing URLs.

The project demonstrates Django's Model–View–Template architecture through an end-to-end application: relational models and migrations, authenticated CRUD, validated forms, reusable templates, administration, automated security tests, and a reproducible deployment process. The implementation follows the supplied Django presentation, especially slides 104–139, and corrects its authentication, route-ordering, draft-redirect, and comment-moderation inconsistencies.

## Screenshots

The following captures show the running application.

![InkSpace homepage with its featured article, editorial layout, and category navigation](docs/screenshots/home-desktop.jpg)

<details>
<summary>Article, author workspace, editor, and mobile views</summary>

### Article and conversation

![Article page with its cover and author details](docs/screenshots/article-desktop.jpg)

### Author workspace

![Personal dashboard with publication counts and article actions](docs/screenshots/dashboard-desktop.jpg)

### Post editor

![Post editor with cover upload, palette, and publication controls](docs/screenshots/editor-desktop.jpg)

### Mobile homepage

<img src="docs/screenshots/home-mobile.jpg" alt="InkSpace homepage on a mobile viewport" width="390">

</details>

## Features

| Area | Implemented behavior |
| --- | --- |
| Accounts | Registration with optional first/last name, required unique email and username, password validation, login, safe local redirects, and POST-only logout. Username/email duplicate checks ignore case. |
| Publishing | Create, read, edit, and delete owned articles; draft/published status; stable unique slugs; timestamps; optional introduction; reading-time estimate; confirmation before deletion. |
| Privacy | Drafts and future-dated publications are visible only to their author through the public site, including their uploaded covers. Ownership checks apply to manipulated URLs and submitted form data. |
| Discovery | Featured article, latest stories, title/body search, category filtering, combined search/category queries, and five posts per page with preserved filters. The featured story counts toward the first page's five posts. |
| Author workspace | Personal article list, total/published/draft counts, status filters, pagination, and working view/edit/delete actions. |
| Public profiles | Author name links, public author pages, and paginated published stories; email addresses and private posts remain undisclosed. |
| Cover images | Optional JPEG, PNG, or WebP upload, replacement, and clearing; verified file contents and extension; maximum 5 MiB, 6000 pixels per side, and 25 megapixels. Four original SVG palettes provide fallback covers. |
| Comments | Authenticated submission on published articles, validation, pending confirmation, and administrator approval/hiding. Only approved responses appear publicly. |
| Administration | Customized category, post, and comment screens with search, filters, author/category autocomplete, publication dates, and bulk moderation actions. |
| Interface | Responsive navigation, article cards, reusable forms, server-side error feedback, success messages, empty states, accessible labels/focus states, live editor word count, footer, and custom 403/404/500 pages. |

Articles use plain text and paragraph breaks. User-provided HTML is escaped. JavaScript provides small enhancements; there is no frontend build step or external asset service requirement.

## Technology

| Layer | Technology |
| --- | --- |
| Language and framework | Python 3.11+; Django 5.2 LTS |
| Persistence | SQLite, Django ORM, versioned migrations |
| Presentation | Django Templates, Bootstrap 5.3.8, custom CSS, minimal JavaScript |
| Authentication | Django's built-in `User`, authentication views, sessions, and password hashing |
| Configuration and images | `python-dotenv`, Pillow |
| Production serving | Waitress WSGI server and WhiteNoise compressed manifest assets |
| Quality assurance | Django test runner, Coverage.py, GitHub Actions |

[requirements.txt](requirements.txt) defines compatible ranges; [requirements-lock.txt](requirements-lock.txt) pins reproducible versions. The validated lock includes Django **5.2.20**, Pillow **12.3.0**, WhiteNoise **6.12.0**, Waitress **3.0.2**, python-dotenv **1.2.4**, and Coverage.py **7.18.0**. Bootstrap and its MIT license are vendored in [static/vendor](static/vendor/).

## Architecture

### Model–View–Template request flow

```mermaid
flowchart LR
    Browser[Browser] --> Middleware[Security and session middleware]
    Middleware --> URLs[Namespaced URL configuration]
    URLs --> Views[Views: authentication and ownership]
    Views --> Forms[Validated Django forms]
    Forms --> Models[Models and ORM]
    Views <--> Models
    Models <--> DB[(SQLite)]
    Views --> Templates[Django Templates]
    Templates -->|HTML response| Browser
    Views -->|Permission-checked cover stream| Media[(Uploaded media)]
    Static[WhiteNoise: local CSS, JS and SVG] --> Browser
```

### Entity relationships

```mermaid
erDiagram
    USER ||--o{ POST : writes
    USER ||--o{ COMMENT : submits
    CATEGORY ||--o{ POST : groups
    POST ||--o{ COMMENT : receives
    USER {
        int id PK
        string username UK
        string first_name
        string last_name
        string email
        string password
    }
    CATEGORY {
        bigint id PK
        string name UK
        string slug UK
        string description
    }
    POST {
        bigint id PK
        int author_id FK
        bigint category_id FK
        string title
        string slug UK
        string excerpt
        text content
        string status
        string cover_style
        string cover_image
        datetime created_at
        datetime updated_at
        datetime published_at
    }
    COMMENT {
        bigint id PK
        bigint post_id FK
        int author_id FK
        text body
        boolean approved
        datetime created_at
    }
```

`USER` is Django's built-in user model; relevant fields are shown above. Categories in use are protected from deletion. Deleting a post cascades to its comments. Post status has a database constraint; slug uniqueness is also enforced by the database. Public queries require both published status and a publication time that has arrived.

### Project structure

```text
InkSpace-Django-Blog/
├── .github/workflows/tests.yml   # Continuous integration
├── blog/
│   ├── models.py                # Category, Post, Comment
│   ├── forms.py                 # Registration, login, posts, comments
│   ├── views.py                 # Public, author, and protected media views
│   ├── urls.py                  # blog: URL namespace
│   ├── validators.py            # Raster image validation
│   ├── admin.py                 # Editorial administration
│   ├── migrations/
│   ├── management/commands/seed_demo.py
│   └── tests/
├── config/                      # Settings, root URLs, errors, WSGI/ASGI
├── docs/                        # Screenshots and verification record
├── scripts/                     # Setup and launch helpers
├── static/                      # CSS, JS, SVG covers, local Bootstrap
├── templates/                   # Public, author, auth, and error pages
├── .env.example
├── .gitignore
├── manage.py
├── requirements.txt
└── requirements-lock.txt
```

The local `.env`, database, uploads, virtual environment, test artifacts, and collected static files are excluded from Git.

## Installation and local development

Install Python **3.11 or newer** and Git. No Node.js installation is needed. Clone the repository:

```sh
git clone https://github.com/arpitanair/InkSpace-Django-Blog.git
cd InkSpace-Django-Blog
```

For a source ZIP, extract it into an `InkSpace` directory and open the folder containing `manage.py` instead. The project release page is [v1.0.0](https://github.com/arpitanair/InkSpace-Django-Blog/releases/tag/v1.0.0).

### Windows — PowerShell

```powershell
.\scripts\setup.ps1
.\scripts\run.ps1
```

The setup script creates `.venv`, installs the lock file, generates a random local `.env` when missing, applies migrations, seeds the demo, collects static assets, and runs Django checks. Existing configuration is preserved. Use `.\scripts\setup.ps1 -SkipDemo` for an empty database; create a category in Admin before writing the first article.

### Linux / macOS

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python scripts/init_env.py
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py check
.venv/bin/python manage.py runserver 127.0.0.1:8000
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). Register your own writer account to create articles. Stop the server with `Ctrl+C`. Commands below use `.venv/bin/python`; on Windows use `.\.venv\Scripts\python.exe`.

### Demo content and administration

```sh
.venv/bin/python manage.py seed_demo
.venv/bin/python manage.py createsuperuser
```

The idempotent seed command creates **5 categories, 4 authors, 12 published articles, 3 private drafts, 6 approved comments, and 3 pending comments**. Rerunning preserves existing records and editorial edits. Demo authors have unusable passwords; the command creates no administrator or shared login credentials.

`createsuperuser` asks you to choose your own administrator credentials. Log in at `/admin/`. To moderate a response, open **Comments**, select it, and run **Approve selected comments** or **Hide selected comments**. Staff access through Admin follows Django's normal permissions.

### Writer workflow

1. Register or log in, then open **Write a story**.
2. Enter a title, category, story, and optional introduction/cover. Choose **Draft** or **Published** and save.
3. Use **My workspace** to filter, preview, revise, publish, or delete your own articles.
4. Readers can explore public author profiles, search the journal, and browse categories.
5. Logged-in readers may submit comments; administrators approve them before publication.

Forms require a 5–200 character title, at least 40 characters of story text, an introduction of at most 300 characters, and comments of 2–2000 characters.

## Application routes

| URL | Behavior |
| --- | --- |
| `/` | Featured article, latest stories, `?q=` search, `?page=` pagination |
| `/category/<slug>/` | Category stories and optional search |
| `/author/<username>/` | Public author profile |
| `/post/<slug>/` | Public article or the author's private preview |
| `/write/` | Authenticated post creation |
| `/post/<slug>/edit/` | Author-only editing |
| `/post/<slug>/delete/` | Confirmation on GET, deletion on POST |
| `/post/<slug>/comment/` | Authenticated POST comment submission |
| `/dashboard/` | Personal articles; optional `?status=draft` or `?status=published` |
| `/accounts/register/`, `/accounts/login/` | Registration and login |
| `/accounts/logout/` | POST-only logout |
| `/media/<path>` | Permission-checked cover image delivery |
| `/admin/` | Administration and moderation |

Application names, including authentication, use the `blog:` namespace. Stable slugs survive title edits, and conflicting generated slugs receive numeric suffixes.

## Testing and verification

**Recorded local result:** 130 automated tests passed; **96% statement coverage** (539 of 560 statements) across application/configuration code, verified on **7 December 2026**. Coverage excludes tests, migrations, and WSGI/ASGI entry points as defined in [.coveragerc](.coveragerc). See [the verification record](docs/verification.md) for commands, environment, results, and browser checks. The workflow badge above displays GitHub's actual CI status independently of this local result.

```sh
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run
.venv/bin/python manage.py migrate --check
.venv/bin/python -m coverage run manage.py test
.venv/bin/python -m coverage report
```

The [test suite](blog/tests/) covers registration/authentication, redirects, CRUD, ownership and forged inputs, private/future publication, profiles, uploaded image validation and access, search/category intersections, pagination, comments/moderation, invalid forms, real CSRF checks, escaping, slug collisions, URL resolution, repeatable seeding, browser security headers, database-outage error rendering, and production static assets. Static integration tests collect into temporary storage and verify that rendered assets are served with `DEBUG=False` and hashed-only WhiteNoise output.

The extracted source ZIP was independently installed into a new virtual environment and passed the same 130 tests and 96% coverage result. Eight additional standard-library release-tool tests check archive safety and credential-scan behavior; they run separately from the application suite. GitHub Actions tests Python 3.11 and 3.14 on Ubuntu and enforces a 90% coverage minimum.

### Verify or rebuild a source archive

```sh
python scripts/test_release_tools.py
python scripts/scan_secrets.py --source
python scripts/verify_release.py --source-only
python scripts/build_source_zip.py
python scripts/verify_release.py outputs/InkSpace-source.zip
```

The builder writes `outputs/InkSpace-source.zip` and its SHA-256 sidecar. The ZIP contains an internal per-file checksum manifest and excludes environments, credentials, local data, uploads, caches and generated assets. In a Git checkout, stage intended release files before building so the Git index supplies the file list; use `--source` to build from the explicit source allowlist in an extracted directory. Before committing or pushing, run `python scripts/scan_secrets.py --staged` to scan indexed file contents.

## Security and configuration

| Boundary | Implementation |
| --- | --- |
| Accounts | Django password hashing, at least 10-character passwords, standard validators, safe login redirects, and session authentication. |
| Mutations | CSRF protection, POST logout/deletion/commenting, server-side validation, explicit form fields, and author checks. |
| Private work | Other authors' draft/future article and cover URLs return 404, including for staff on the public site. Unauthorized edits to public posts return 403. |
| User content | Template escaping; plain-text articles/comments; UUID upload filenames; verified raster bytes, extension, dimensions, and size. |
| Responses | HttpOnly/SameSite cookies, content-type and clickjacking protection, a self-hosted content security policy, restricted device permissions, and custom CSRF recovery. |
| Secrets | Environment-managed secret key, ignored local configuration, explicit production hosts/origins, and secure HTTPS defaults when debug is disabled. |

Configuration is read from environment variables and a local `.env`. `DJANGO_SECRET_KEY` must be a unique random value of at least 50 characters. Local setup enables debug; production must explicitly disable it.

| Variable | Purpose / default |
| --- | --- |
| `DJANGO_SECRET_KEY` | Required secret; generated by local setup |
| `DJANGO_DEBUG` | Development/debug mode; defaults to `False` |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated hosts; defaults to local loopback hosts |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Comma-separated trusted HTTPS origins |
| `DATABASE_PATH`, `MEDIA_ROOT` | Persistent database/media paths; default to project-local storage |
| `DJANGO_TIME_ZONE` | Time zone; defaults to `UTC` |
| `DJANGO_SECURE_COOKIES`, `DJANGO_SECURE_SSL_REDIRECT` | Default to enabled when debug is disabled |
| `DJANGO_SECURE_HSTS_SECONDS` | Defaults to one year in production, zero in development |
| `DJANGO_TRUST_PROXY_HTTPS` | Enable only behind a trusted proxy that replaces forwarded protocol headers |

## Deployment

Use persistent storage for SQLite and uploaded media, install the pinned dependencies, and configure an HTTPS reverse proxy in front of Waitress. Create the configured storage directories and give the application account write access before migrating. Example production environment values:

```dotenv
DJANGO_SECRET_KEY=<a newly generated secret of at least 50 characters>
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=blog.example.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://blog.example.com
DATABASE_PATH=/srv/inkspace/data/db.sqlite3
MEDIA_ROOT=/srv/inkspace/data/media
```

```sh
.venv/bin/python manage.py migrate --noinput
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py check --deploy
.venv/bin/python -m waitress --listen=127.0.0.1:8000 config.wsgi:application
```

Run Waitress under your host's process supervisor. WhiteNoise serves compressed, fingerprinted static assets. Configure HTTPS before enabling HSTS, and use the proxy trust setting only when the proxy controls the forwarded header. Use the WSGI server for production; `runserver` is for local development.

When a controlled reverse proxy on the same host terminates TLS, make it replace `X-Forwarded-Proto`, set `DJANGO_TRUST_PROXY_HTTPS=True`, and add `--trusted-proxy=127.0.0.1 --trusted-proxy-headers=x-forwarded-proto` to the Waitress command. Adjust the trusted address for your actual proxy; Waitress otherwise strips untrusted forwarded headers.

**Keep `/media/` routed through Django.** A public filesystem alias would bypass draft-cover authorization. Media responses use `private, no-store`. Replaced, cleared, or deleted covers become unreachable through the application; old files are retained on disk and require an operational retention policy. Back up uploaded media together with the database, using SQLite's backup interface for a consistent database snapshot.

Custom 403/404/500 pages are active in production. CSRF failures provide a usable recovery link, and the 500 handler avoids database-dependent navigation so it can render during a database outage.

## Future enhancements

- Email verification, password reset, and notification preferences.
- Sanitized Markdown or rich-text authoring with revision history.
- Bookmarks, reactions, and author subscriptions.
- PostgreSQL and a compatible protected media backend for larger deployments.
- Editorial review roles and a documented REST API.

## License

InkSpace is available under the [MIT License](LICENSE). Vendored Bootstrap retains its own [MIT license notice](static/vendor/BOOTSTRAP-LICENSE.txt).
