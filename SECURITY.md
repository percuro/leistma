# Security policy

## Reporting a vulnerability

Please report vulnerabilities **privately** via GitHub: on the repository page, open the **Security** tab and choose **Report a vulnerability**. Do not open a public issue.

Include what you found, how to reproduce it, and the version (`GET /api/health` shows it). You will get an answer within a week. Fixes are released as soon as possible and credited in the changelog unless you prefer otherwise.

## Supported versions

Only the latest release receives security fixes. Updating is a higher version in `compose.yaml` and a `docker compose pull && docker compose up -d` (see [docs/self-hosting.md](docs/self-hosting.md)).

## Scope notes

- The app is designed to run behind a TLS reverse proxy, with the container port bound to localhost.
- Login through an OpenID Connect provider accepts only asymmetrically signed ID tokens and links accounts by issuer and subject, never by e-mail address (see [docs/oidc.md](docs/oidc.md)).
- Rate limits and the first-run setup token are kept in memory; run a single instance (see [docs/configuration.md](docs/configuration.md#limits)).
- Logins, failed attempts, blocks and changes to accounts are kept in a security log for `SECURITY_LOG_DAYS` (default 180), with IP addresses only shortened and only for failed attempts and blocks (see [docs/self-hosting.md](docs/self-hosting.md#security-log)).
- Bookings, balances and IBANs are stored in the clear on the `/data` volume and are part of every backup: encrypt backups. Whoever has access to the server can read the database.
- Each account is private, shows only its balance, or is shared; the server decides that for every answer, also for sums, counts and suggestions. Admins of the instance have no view of private accounts in the app. What the household can still find out about each other is listed in [docs/imports.md](docs/imports.md#what-others-in-the-household-can-find-out).
- Files from the bank are read in memory and not kept; what is stored of a line is the booking it makes or may make, or, if it could not be read, its text. XML is read without external entities, and size and number of lines are limited.
- leistma holds no bank login and makes no requests to banks. Outgoing connections go only to the OpenID Connect provider and the mail server, if they are set up.
- Settings are checked strictly at startup: an unknown value for a switch such as `CSRF_PROTECTION` stops the start instead of meaning "off".
- Release images are built only after all checks pass and are signed with cosign (see [docs/self-hosting.md](docs/self-hosting.md#verify-the-image)).
