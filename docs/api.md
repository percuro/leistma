# Keys for other apps

Other apps can read what the household's overview shows with a key: a start page for the household such as vorzimma, Home Assistant or a shortcut shows how much is free until payday and what is due. A key can do nothing else. It cannot log in, change anything, read the bookings or the account, or create other keys.

## Creating a key

In the profile, under **Keys for other apps**: give it a name ("Start page") and choose how long it is valid (30, 90 or 365 days, or until revoked). The key is shown once; copy it into the other app. The server keeps only a hash of it.

| May | Allows |
|---|---|
| read | `GET /api/v1/overview/today` |

A key belongs to its person and answers for them alone. When the person is deactivated or deletes the account, the key stops working. Revoking it in the profile takes effect at once. The profile lists when each key was used last; creating and revoking appear in the person's security log, and a wrong key appears among the failed attempts of the instance.

Each person can have up to 20 keys.

## Reading the overview

Send the key as a bearer token, without a cookie:

```sh
curl -H "Authorization: Bearer ak_…" https://money.example.org/api/v1/overview/today
```

```json
{
  "date": "2026-11-24",
  "to_review": 3,
  "free": {"cents": 64210, "per_day_cents": 10702, "until": "2026-11-30", "until_payday": true, "known_on": "2026-11-23"},
  "due": [{"contract_id": 7, "name": "Electricity", "day": "2026-11-27", "cents": -9000}]
}
```

Amounts are whole cents in euros; what goes off the account is negative.

`free` is what the person can still spend until `until`, the same amount as on *Today*: with everything due before then, what is put aside for yearly costs and the buffer already taken off. Below zero, so much is missing. `until` is the next payday, or the first of the next month when no payday is known (`until_payday` is then `false`). `known_on` is the last day the bookings are known for; when it is a while ago, the amount is an estimate. `free` is `null` as long as no everyday account has a balance.

`due` are the contracts that will be paid from today until then, the next one first. Its page is `/fixed?open=contract-7`.

`to_review` is how many questions wait in the bookings view: lines of a file that may be there twice, payees without a category, and places where the balance does not add up. Accounts others keep private are not counted.

## Pages to link to

`/today`, `/bookings`, `/fixed`, `/wealth` and `/pension`. See [Opened from another app](oidc.md#opened-from-another-app-viaprovider) for `?via=provider`.

## Stability

`GET /health` and `GET /v1/overview/today` are stable: fields are only added, never removed or changed, and a test compares them with the first release on every change. Everything else under `/api/v1` serves the web app and may change in any release; a key cannot reach it anyway.

## Errors

Errors come as `{"detail": {"code": "…", "params": {…}, "message": "…"}}`.

| Status | Code | Meaning |
|---|---|---|
| 401 | `token_invalid` | Unknown, revoked or expired key, or the account is deactivated |
| 403 | `token_not_allowed` | A key cannot use this address |
| 403 | `token_missing_scope` | The key may not do this (`params.scope`) |
| 429 | `too_many_attempts` | Too many wrong keys from this address; wait a quarter of an hour |
