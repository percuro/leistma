# Contributing

Thanks for your interest! Bug reports, ideas and pull requests are welcome.

## Before you start

- For larger changes, open an issue or discussion first so we can agree on the approach.
- The product idea is deliberately focused: what is left until payday, what is coming up, and whether it will be enough in old age. leistma only reads; it never transfers money, recommends no products and does not judge. Ask in an issue before building something large.
- **Never add real bookings**, neither as test data nor in a screenshot: use the invented files in `backend/tests/bank_files.py`.
- No code copied from other importers and no data under a licence that rules out commercial use; describe a file format in your own words and name the source.
- Read [docs/development.md](docs/development.md) to set up the backend, frontend and tests.

## Pull requests

- One topic per pull request, with tests for changed behaviour.
- All checks must pass: `ruff check`, `ruff format --check`, backend unit tests, `npm run lint`, `npm test`, `npm run build`, and the Playwright end-to-end tests (`e2e/local.sh` runs them like CI would).
- Database changes need an Alembic migration.
- English for code, comments, docs and commit messages.
- The CLA bot asks you to sign the [Contributor License Agreement](CLA.md) once, by commenting on your pull request. This is needed because the project is also licensed commercially.

## Reporting security issues

Please do not open public issues for vulnerabilities; see [SECURITY.md](SECURITY.md).

## Code of conduct

Be kind and constructive; see [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
