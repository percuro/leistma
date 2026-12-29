# leistma

> **leistma**: Austrian for "let's afford it".

A small, self-hosted money planner for a household. It answers three questions: What is left until payday? What is coming up? Will it be enough in old age?

> Status: **1.0.0-rc.1**, the last trial before 1.0.0, in the author's household. Everything on this page works and is tested. What other apps build on, the settings, the export and the data volume stay compatible until 2.0; see [Stability](docs/api.md#stability).

- **Files instead of a bank login.** Read in exports of DKB, N26, Trade Republic or any other bank ([how](docs/imports.md)). Files may overlap; nothing is booked twice and nothing is left out silently.
- **Private first.** Everyone has their own login. Each account is private, shows only its balance, or is shared; the server enforces it.
- **Sorts by itself**, with rules you can read and what it learned from you. No booking leaves your server, unless you [share one in teilma](docs/sharing.md).
- **Old age by German law.** What the statutory pension, contracts and savings come to each month after tax and insurance, in today's money, as a range. Every assumption is open, every rule names its law ([how](docs/pension.md)).
- **Only reads.** leistma never transfers money, gives no advice on products, and does not judge what you spend.
- Works on the phone as an app on the home screen, light and dark, in German and English.

## Run it

```bash
mkdir leistma && cd leistma
curl -fsSLO https://raw.githubusercontent.com/percuro/leistma/main/compose.yaml
curl -fsSL https://raw.githubusercontent.com/percuro/leistma/main/.env.example -o .env   # set PUBLIC_URL
docker compose up -d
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

## Sibling projects

[vorzimma](https://github.com/percuro/vorzimma) (the household's overview), [kochma](https://github.com/percuro/kochma) (kitchen), [pomale](https://github.com/percuro/pomale) (habits), [machma](https://github.com/percuro/machma) (chores), [fahrma](https://github.com/percuro/fahrma) (shared cars), [rennma](https://github.com/percuro/rennma) (training) and [teilma](https://github.com/percuro/teilma) (shared expenses) are by the same author: hosted the same way, under the same license, and built with the same [design language](docs/design-language.md) in a different character. Each works on its own; together they show the day in vorzimma ([how to set them up](https://github.com/percuro/vorzimma/blob/main/docs/suite.md)).

## License

[PolyForm Noncommercial 1.0.0](LICENSE) with an [addendum](LICENSE-ADDENDUM.md). Commercial use: [COMMERCIAL.md](COMMERCIAL.md).
