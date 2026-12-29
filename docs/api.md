# Keys for other apps

Other apps can read what the household's overview shows with a key: a start page for the household such as vorzimma, Home Assistant or a shortcut shows how much is free until payday and what is due. A key can do nothing else, except let somebody in if an admin of the instance allowed that while [connecting](#inviting-somebody-from-there). It cannot log in, change anything, read the bookings or the account, or create other keys.

## Creating a key

In the profile, under **Keys for other apps**: give it a name ("Start page") and choose how long it is valid (30, 90 or 365 days, or until revoked). The key is shown once; copy it into the other app. The server keeps only a hash of it.

| May | Allows |
|---|---|
| read | `GET /api/v1/overview/today` |
| invite | `POST /api/v1/connect/invitations` (only by [connecting](#inviting-somebody-from-there), from 1.0.0) |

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

## Connecting vorzimma

From 0.1.0-rc.3. With `VORZIMMA_URL` set, vorzimma can ask for its key itself instead of having one copied over. The person starts in vorzimma, leistma opens and says in words what vorzimma may read; one tap later both are connected. The key is an ordinary one with **read**: listed in the profile under the host of `VORZIMMA_URL`, revoked there or in vorzimma.

How it works, for the curious and for other start pages:

1. The start page opens `/connect#state=…&code_challenge=…&scopes=read` in the browser: `state` is random (16 to 128 characters of `A–Z a–z 0–9 _ -`), `code_challenge` the base64url SHA-256 of a secret it keeps (as in PKCE, `S256`). Both are in the fragment, so no server and no log sees them. With `?via=provider` before the `#`, someone logged out goes straight to the login provider.
2. The person agrees. The browser goes to `VORZIMMA_URL/connected#code=…&state=…`, or with `#error=declined&state=…`. The address is the configured one, never one from the request.
3. The start page's server collects the key, once and within two minutes:

```sh
curl -X POST https://money.example.org/api/v1/connect/token -H "Content-Type: application/json" \
  -d '{"code": "…", "code_verifier": "…"}'
# 201 {"token": "ak_…", "scopes": ["read"], "account": "Alex"}
```

A wrong secret uses the code up. Scopes this version does not know are left out, so an older leistma can be connected with a newer start page. `DELETE /api/v1/connect/token` with the key itself revokes it: that is how a start page ends the connection from its side.

### Inviting somebody from there

From 1.0.0-rc.1. An admin of the instance can let the start page give others an account here: then one invitation, made there, is enough for all the apps of the household.

1. The start page also asks for `invite`. leistma says so in words, and only to an admin of the instance; for everybody else the scope is left out of the answer. A key made by hand never has it.
2. When the invited person gets to leistma, the start page's server fetches a one-time link for them with the admin's key. It makes an ordinary account and is valid for half an hour:

```sh
curl -X POST https://money.example.org/api/v1/connect/invitations -H "Authorization: Bearer ak_…"
# 201 {"token": "…", "expires_at": "2026-12-29T10:30:00"}
```

   If they need another one (the half hour is over, or they broke off), send the earlier link along: `{"instead_of": "<token>"}`. That one stops working, so nobody ever holds two. If somebody already came in with it, there is no other one: the answer is 409 `invite_used`, and they come to `/connect` without a link and log in.

3. It opens `/connect` for them as above, with `&invite=<token>` and, if it likes, `&name=…&username=…` as suggestions. leistma shows one page: what the start page may do, and one button that makes the account (with the login provider or a password) and connects. Somebody with an account connects with that one, and the link stays unused.

Nobody sees anything of the other: whoever comes in this way starts with an empty account of their own. At most 20 links a day for each key. It stops working as soon as the owner of the key is no admin of the instance any more, or the key is revoked; what it made stands in the security log.

## Stability

From 1.0 on, leistma follows [Semantic Versioning](https://semver.org/) for everything you can build on. **Stable until 2.0** are:

- **The API you can reach with a key:** `GET /api/v1/overview/today`, how [vorzimma is connected](#connecting-vorzimma) and lets others in (`POST` and `DELETE /api/v1/connect/token`, `POST /api/v1/connect/invitations`), and `GET /api/health`. They are marked `x-stability: stable` in the API description.
- **The error format and the codes** [below](#errors).
- **The settings** in [configuration](configuration.md): names, meaning and defaults.
- **The export of your data:** the JSON document names its format, `account-export/1`, and only gets new fields.
- **The data volume:** every 1.x starts on the data of an earlier one, also of a 0.1.0-rc, and migrates it.

Within 1.x nothing of this is removed or renamed, no request field becomes required, no limit becomes stricter and no field that always had a value becomes null. What may be added: operations, optional request fields, response fields, error codes and values of an enum (another category, for example). So **ignore fields and values you do not know** instead of failing on them. A test in every build compares the stable API with the one of 1.0.0.

**Internal** are all other operations under `/api/v1`. They serve the web app and may change in any release; a key cannot reach them.

**Not part of the promise** are the texts for people (`message`).

## Errors

Errors come as `{"detail": {"code": "…", "params": {…}, "message": "…"}}`.

| Status | Code | Meaning |
|---|---|---|
| 400 | `connect_code_invalid` | Wrong, used or expired code, or the wrong secret for it: start again |
| 401 | `token_invalid` | Unknown, revoked or expired key, or the account is deactivated |
| 403 | `token_not_allowed` | A key cannot use this address |
| 403 | `token_missing_scope` | The key may not do this (`params.scope`) |
| 403 | `instance_admin_only` | Only an admin of the instance can invite: the owner of the key is none (any more) |
| 404 | `connect_off` | `VORZIMMA_URL` is not set |
| 422 | `connect_nothing_known` | None of the scopes asked for exists here |
| 429 | `too_many_attempts` | Too many wrong keys from this address (valid ones go on); wait a quarter of an hour. Or more than 20 invitations in a day with this key |
