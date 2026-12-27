# leistma

> **leistma**: Austrian for "let's afford it".

A small, self-hosted money planner for a household. It answers three questions: What is left until payday? What is coming up? Will it be enough in old age?

> Status: **being built**, not released yet. Everything on this page works on the machine it was written on; it has not been in daily use yet.

- **Files instead of a bank login.** Read in exports of DKB, N26, Trade Republic or any other bank ([how](docs/imports.md)). Files may overlap; nothing is booked twice and nothing is left out silently.
- **Private first.** Everyone has their own login. Each account is private, shows only its balance, or is shared; the server enforces it.
- **Sorts by itself**, with rules you can read and what it learned from you. No booking leaves your server, unless you [share one in teilma](docs/sharing.md).
- **Old age by German law.** What the statutory pension, contracts and savings come to each month after tax and insurance, in today's money, as a range. Every assumption is open, every rule names its law ([how](docs/pension.md)).
- **Only reads.** leistma never transfers money, gives no advice on products, and does not judge what you spend.
- Works on the phone as an app on the home screen, light and dark, in German and English.

## Run it

```bash
cp .env.example .env      # set PUBLIC_URL
docker compose up -d --build
docker compose logs app   # the setup token for the first account
```

A TLS reverse proxy belongs in front: [docs/self-hosting.md](docs/self-hosting.md).

## Documentation

| | |
|---|---|
| [Self-hosting](docs/self-hosting.md) | Installation, updates, backups, accounts |
| [Configuration](docs/configuration.md) | All settings |
| [Login through your own provider](docs/oidc.md) | OpenID Connect |
| [Reading in files](docs/imports.md) | Formats, duplicates, categories, what others see |
| [How leistma works things out](docs/planning.md) | Contracts, what is free until payday, savings, shared costs |
| [How leistma works out old age](docs/pension.md) | What to type in, the law behind it, what is left out |
| [Sharing a booking in teilma](docs/sharing.md) | What goes there, and what others see |
| [Keys for other apps](docs/api.md) | The part of the API that is stable |
| [Development](docs/development.md) | Structure, tests |
| [Design language](docs/design-language.md) · [Accessibility](docs/accessibility.md) | |

## License

[PolyForm Noncommercial 1.0.0](LICENSE) with an [addendum](LICENSE-ADDENDUM.md). Commercial use: [COMMERCIAL.md](COMMERCIAL.md).
