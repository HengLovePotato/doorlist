# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| 0.1.x | ✅ |

## Reporting a vulnerability

Please **don't** open a public issue. Use GitHub's
[private vulnerability reporting](https://github.com/YOUR-USERNAME/doorlist/security/advisories/new)
and include what you found, how to reproduce it and what an attacker could do. You'll get
an acknowledgement within a few days and a fix or a plan as soon as we've confirmed it.

## How Doorlist protects data

| Area | Measure |
| --- | --- |
| Passwords | Django PBKDF2 hashing; validators reject short, common, numeric-only and name-like passwords |
| Sessions | JWT access tokens (30 min) and rotating refresh tokens (14 days), HS256 signed with `JWT_SIGNING_KEY` or `DJANGO_SECRET_KEY` |
| Token storage | iOS Keychain / Android Keystore via `expo-secure-store`; `localStorage` on the web build |
| Brute force | auth endpoints share a per-IP rate limit (`AUTH_THROTTLE_RATE`) |
| Authorization | per-event roles checked in the service layer; unlisted events return `404` to outsiders; ticket codes and guest emails are only returned to the guest and event staff |
| Input | serializer validation, domain checks and PostgreSQL check constraints |
| Transport | run the API behind HTTPS; set `SECURE_COOKIES`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS` |
| CORS | only origins in `CORS_ALLOWED_ORIGINS`, only for `/api/*` |
| Containers | the API runs as a non-root user; no secrets are baked into images |
| Secrets | none in the repository; `.env` files are git-ignored and `.env.example` holds placeholders |
| Dependencies | Dependabot for pip, npm, Docker and GitHub Actions |

## Known gaps

- Refresh tokens can't be revoked server-side before they expire (no token blacklist yet).
- The web build keeps tokens in `localStorage`, which an XSS bug could read. The app renders
  no user HTML, but treat the web build as a convenience, not the primary client.
- Demo accounts (`*@doorlist.test`, password `doorlist-demo`) exist only when seeded; never
  run `seed_demo` against a production database.
