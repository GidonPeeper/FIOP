# Maintaining Fiop

The jobs someone with code knowledge has to do so the app stays right, each
with the files to change and how to check the result. Users do not need this
page: for them there is the check-up in Settings and
[TROUBLESHOOTING.md](TROUBLESHOOTING.md).

Run the tests after every change (no network or keys needed):

```bash
.venv/bin/python -m unittest discover -s tests -t .
```

## How the app knows its rules are old

Some of what the app shows was true on a date. `backend/rules.py` holds those
dates and tells the user when one has passed, on the card that uses it and on
the check-up (`backend/checkup.py`). Nothing stops working; the app says what
is old until someone updates it.

| Rules | Date kept in | Notice when |
|---|---|---|
| UK tax figures | `rules.UK_TAX_YEAR`, `rules.UK_RULES_CHECKED` | a later UK tax year has started (6 April) |
| Country pages | `backend/countries/<CC>.json`: `tax_year`, `checked_on` | the page's tax year ended, or it was checked over ~13 months ago |
| Broker steps | `backend/broker_catalog.json`: `researched_on` | checked over 18 months ago |
| The app itself | git, or `backend/build.json` in the downloaded app | a newer release (the downloaded app) or a newer commit on `main` (from the code, only if the user switched on the check) |

## Every year: the UK tax year (6 April)

Also after each UK Budget (usually in the autumn), which can change next year's
figures.

1. **Read the official figures** for the new tax year:
   - the Budget's *Overview of tax legislation and rates*, Annex A
     (gov.uk/government/publications, search "OOTLAR"; last year's link is in
     `backend/advisors.py`);
   - https://www.gov.uk/income-tax-rates and `/income-tax-rates/income-over-100000`;
   - https://www.gov.uk/capital-gains-tax/allowances and `/capital-gains-tax/rates`;
   - https://www.gov.uk/tax-on-dividends;
   - https://www.gov.uk/individual-savings-accounts;
   - https://www.gov.uk/apply-tax-free-interest-on-savings;
   - https://www.gov.uk/tax-on-your-private-pension/annual-allowance;
   - https://www.gov.uk/guidance/rates-and-thresholds-for-employers-2027-to-2028
     (change the years) for National Insurance and the monthly payroll thresholds.
2. **Change the figures that changed**, each next to the link it came from:
   - `backend/advisors.py`, the block "UK RATES AND ALLOWANCES" (ISA, CGT,
     dividends, income tax bands, savings, pension);
   - `backend/uktax.py`: `CGT_ANNUAL_EXEMPT_GBP`, `DIVIDEND_ALLOWANCE_GBP`,
     `ISA_ALLOWANCE_GBP`;
   - `backend/paye.py`: allowance, bands, rates, NI thresholds, `NI_MONTHLY`;
   - `backend/harvest.py`: `DEFAULT_RATE_PCT` and the rules text at the top;
   - `backend/countries/GB.json`: `tax_year` (label `2027/28`, return date),
     the figures in `topics`, `checked_on`.
3. **Change the year in one place:** `backend/rules.py`, `UK_TAX_YEAR = "2027/28"`
   and `UK_RULES_CHECKED` = the day you checked. The cards then stop showing
   "These figures use the 2026/27 rules".
4. **Check:**
   - `tests/test_advisors.py` fails if `advisors.py` and `uktax.py` disagree;
   - `tests/test_paye.py` holds hand-worked payslips: work the new examples out
     by hand (or with HMRC's calculator) and update the expected numbers;
   - `tests/test_uktax.py`, `tests/test_harvest.py`, `tests/test_countries.py`;
   - `tests/test_checkup.py` follows `UK_TAX_YEAR` by itself;
   - `python -c "from backend import rules; from datetime import date; print(rules.uk_notice(date(2027, 4, 6)))"`
     prints `None` once the year is updated.

## About once a year: a country page

Each file in `backend/countries/` describes one tax year. The format is in
`backend/countries/SCHEMA.md`.

1. Open the official pages listed in the file (`official`, and each topic's
   `sources`). Check every figure and sentence.
2. Change what changed; set `tax_year` to the new year and `checked_on` to today.
   Move items from `upcoming` into the topics once they are law.
3. Check: `.venv/bin/python -m unittest tests.test_countries` (every file must
   follow the schema), then open the Money tab with that country chosen.

## Every year or so: the broker steps

`backend/broker_catalog.json` has the steps to make a key or export a statement
at 49 brokers and banks. Brokers move their menus.

1. For each institution, follow its `docs_url` (the broker's own help page)
   and compare the `steps`, `report_name` and `notes`.
2. Steps you could not confirm on the broker's own pages get `"verified": false`
   and the reason in `notes` (the app shows a warning).
3. Set the top-level `researched_on` to today (the app shows the date next to
   the steps, and the check-up warns 18 months later).
4. Check: `.venv/bin/python -m unittest tests.test_connections`, then go
   through Settings → Add an account for the brokers you changed.

## When a share has no price: the ticker table

`backend/instruments.py`, `TICKERS`, maps an ISIN to a Yahoo Finance ticker.
An ISIN not in the table is looked up on Yahoo by itself (kept in
`data/tickers_found.json`), so the table is only needed when that lookup picks
the wrong listing or finds nothing.

1. Find the ticker: search the ISIN or name on https://finance.yahoo.com, or
   with the app's own search. Prefer the listing in the currency the user
   trades in (`.AS`, `.DE`, `.PA`, `.MI` euros; `.L` pounds; none for US).
2. Add `"ISIN": "TICKER"` in the right group. `""` means "no usable price"
   (delisted).
3. Check: `.venv/bin/python -m unittest tests.test_core_numbers tests.test_connections`.

## Every few months: dependencies

Two files name the Python packages:

- `requirements.in`: what the app needs, by name and lowest version. Edit this one.
- `requirements.txt`: made from it. It pins every package (also the ones the
  packages need themselves) to one version with its checksum, for every
  system and Python 3.10 and up. Everyone installs from it (`run.sh`,
  `run.bat`, Docker, Render), with `--require-hashes`: pip refuses a file that
  does not match. `./run.sh` reinstalls when it changes, so users get the new
  versions with the next update.

`desktop/requirements.in` and `desktop/requirements.txt` are the same pair
for building the downloadable app.

Dependabot (`.github/dependabot.yml`) cannot make these files for every system,
so it only opens a pull request when a package has a known security problem.
Do not merge that pull request: make the files again by hand, about once a
month and when Dependabot warns:

1. Make both files again, with [uv](https://docs.astral.sh/uv/) (`pip install uv`):

   ```bash
   uv pip compile requirements.in --universal --python-version 3.10 --generate-hashes --upgrade -o requirements.txt
   uv pip compile desktop/requirements.in --universal --python-version 3.12 --generate-hashes --upgrade -o desktop/requirements.txt
   ```

   Leave `--upgrade` out to keep the versions and only add a new package.
2. Look for known problems: `pip install pip-audit`, then
   `pip-audit -r requirements.txt --require-hashes`.
3. In a fresh folder: `python3 -m venv .venv && .venv/bin/pip install --require-hashes -r requirements.txt`.
4. Run the tests, start the app, look at every tab and at Settings, upload a
   sample statement (`data/*.sample.*` or a made-up PDF).
5. Most likely to break: **yfinance** (prices), **pdfplumber** (statement
   PDFs: `tests/test_importers_csv_pdf.py`), **fastapi/starlette** (the test
   client), **mcp** (`tests/test_mcp.py`).
6. Raise a minimum in `requirements.in` only when the app needs it.
7. Make the list of other projects' licences again, in an environment with
   the new packages (`pip install --require-hashes -r desktop/requirements.txt`):
   `python desktop/notices.py`. It writes `THIRD_PARTY_NOTICES.md`.

The same goes for the rest of what a build pulls in: the workflows name each
action by its commit, the `Dockerfile` names its base image by its checksum,
and `.github/workflows/desktop.yml` checks the Python installer's SHA-256.
Dependabot proposes newer actions and images; a newer Python installer needs
its new checksum in the workflow.

## When Yahoo changes something

Signs: users see "No live prices right now"; the check-up says "Prices are
not coming in" for everyone, not one share. The tests use a fake Yahoo, so
they do not notice.

1. First try a newer yfinance: `.venv/bin/pip install -U yfinance`, restart.
2. Check by hand:
   `.venv/bin/python -c "import yfinance as yf; t=yf.Ticker('AAPL'); t.history(period='1d'); print(t.history_metadata.get('regularMarketPrice'))"`
3. Where Yahoo is used: `backend/prices.py` (live prices, `_fetch_one`),
   `closes.py` and `trend.py` (history), `fx.py` (exchange rates), `market.py`
   (indices, sparklines, news), `sectors.py`, `lookup.py` (search),
   `instruments.py` (ISIN lookup). Fix the one that broke; keep the fake in
   `tests/test_cache.py` in line with the real answer.
4. If yfinance itself is fixed upstream, raise its minimum in `requirements.in` and make
   `requirements.txt` again (see "dependencies" above).

## How a change reaches users

Every commit on `main` is the new version for people who run the code. The
downloaded app gets a new version only with a release.

| User runs it | They update with | They hear about it |
|---|---|---|
| the downloaded app | the download button in Settings → Version and updates | the check-up (the daily check is on unless they switched it off) |
| from the code | `./run.sh update` (`git pull --ff-only`, then reinstall if `requirements.txt` changed) | the check-up, if they switched on the daily check |
| on Render, from a fork | **Sync fork** on GitHub; Render then deploys | the check-up, likewise |
| with Docker | `git pull`, `docker compose up -d --build` | the check-up, likewise |

So:

- **Keep `main` working.** The tests run on every push and pull request
  (`.github/workflows/ci.yml`). Run them before you push too.
- **Write commit subjects in plain words.** `./run.sh update` shows them to
  users as "What changed".
- **Never break old data.** Users keep their `data` folder for years: new code
  must read files written by old code. If the backup format must change, raise
  `backup.FORMAT` and keep reading the old one.
- **New data files** go in `vault.FILES` (`backend/vault.py`), so they are in
  the cloud copy and the backup.
- **Say it in the app.** A change users must act on (a new setting, a renewed
  key) belongs in the check-up as a finding, not only in the notes.

## Making a release

Releases so far: 0.1.0, 0.2.0, 0.3.0, 0.3.1 and 0.4.0 (see [CHANGELOG.md](CHANGELOG.md)).

1. Move the "Unreleased" lines in `CHANGELOG.md` under the new version and
   date.
2. On GitHub, publish a release with a tag such as `v0.4.0`.
   `.github/workflows/desktop.yml` then builds the app for Mac (Apple silicon
   and Intel) and Windows, checks that each one starts, and attaches the three
   downloads and `SHA256SUMS.txt` to the release.
3. Keep the file names: `backend/version.py` (`ASSETS`) and the README link to
   `Fiop-Mac.dmg`, `Fiop-Mac-Intel.dmg` and `Fiop-Windows-Setup.exe`.
4. Download one and open it. The installers are not code-signed, so the Mac
   and Windows warnings in the README still apply.

To try a build without publishing: **Run workflow** on the Desktop app
workflow, or `python desktop/build.py 0.0.1` on your own computer.

## Adding a check to the check-up

`backend/checkup.py`: write `_check_something(ctx)` that returns findings made
with `_finding(id, level, title, why, action, target, target_label)`, and add it
to `CHECKS`. Rules: only what the app knows (no guesses, no slow network calls:
use the caches), plain words, and an action the user can do without a
terminal where possible. Test it with and without the condition in
`tests/test_checkup.py`. If the action needs help text, add a section to
`TROUBLESHOOTING.md` and link its anchor.
