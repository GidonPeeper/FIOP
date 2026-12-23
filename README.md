# <img src="frontend/logo.svg" width="36" height="36" align="top" alt=""> Fiop: finances in one place

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-AGPL--3.0-blue)
![Runs locally](https://img.shields.io/badge/Runs-on%20your%20computer-0a7)
![MCP](https://img.shields.io/badge/Claude-MCP%20server-d97757)

Your investments, cash and income from several brokers and banks in one
dashboard. Open source, and it runs on your own computer.

- **Your data stays with you.** It lives in one folder on your computer.
  There is no account to create and no company server. The app does fetch
  prices and news: see [What leaves your computer](#what-leaves-your-computer).
- **Read-only.** The app has no code to trade or move money. It asks for
  read-only keys or statement files.
- **Ask Claude (optional).** Chat in the app with your own Anthropic API key,
  or connect the Claude app, and ask "how did my portfolio do this month?"

One person built Fiop, with heavy use of an AI coding assistant; more than 800
tests run on every push (Python 3.10 to 3.13, on Linux, Mac and Windows) and
every package is pinned to one version with a checksum.

![The Overview tab: portfolio value, total return and a performance chart](docs/screenshots/overview.png)

| Holdings | Analysis |
|---|---|
| ![Every position across brokers, with the day's change and unrealised gain](docs/screenshots/holdings.png) | ![A written summary, a health score, a correlation table and a stress test](docs/screenshots/analysis.png) |
| **Net worth** | **On a phone, in dark mode** |
| ![Net worth: assets and liabilities, and cash interest](docs/screenshots/money.png) | <img src="docs/screenshots/phone.png" width="300" alt="The Overview tab on a phone in dark mode"> |

The screenshots show the example data the app starts with.

## What you get

| Tab | What it shows |
|---|---|
| **Overview** | Portfolio value, today's change, and total return split into unrealised gain, realised gain, dividends, interest and fees. A performance chart you can compare with the S&P 500. A portfolio map: one block per holding, sized by its share and coloured by today's change. Top movers, allocation, market indices and news |
| **Holdings** | Your positions, merged across brokers by ISIN, with a total. Closed positions, a watchlist and an earnings calendar |
| **Analysis** | A written summary, a health score, risk figures, a stress test, a correlation table, a 10-year projection, trading costs at three brokers and a small-cap screener |
| **Income & tax** | Monthly cash flow. Dividends and interest received and expected, and realised gains by year. UK tax-year figures, tax-loss checks for the UK, US and NL, and how tax on investments works in your country |
| **Net worth** | What you own and owe (investments, cash, savings, pensions, things you own, loans), and whether your cash earns the best rate you have |

The search at the top looks up a share, fund, index, currency or crypto by
name, ticker or ISIN: price, chart, key numbers (P/E, margins, debt, dividend
yield and more) and what you hold of it.

In **Settings** you choose your country, currency (EUR, GBP or USD) and
colours. 23 countries have a page on how tax on investments works there, with
links to the official sources and the date it was checked. The app's own tax
calculations cover the UK, the US and the Netherlands only. All of it is
general information, not advice.

## Start

Download the app and open it:

- [**Mac** with Apple silicon (M1 or newer, macOS 13+)](https://github.com/GidonPeeper/FIOP/releases/latest/download/Fiop-Mac.dmg)
- [**Mac** with an Intel processor, macOS 15+](https://github.com/GidonPeeper/FIOP/releases/latest/download/Fiop-Mac-Intel.dmg)
- [**Windows** 10 or 11](https://github.com/GidonPeeper/FIOP/releases/latest/download/Fiop-Windows-Setup.exe)

Apple menu → About This Mac shows "Chip: Apple M…" on a Mac with Apple
silicon.

The app is not signed by Apple or Microsoft, so your computer asks if you
trust it the first time:

- **Mac:** open the download and drag Fiop to Applications, then open Fiop.
  When the Mac says it can't check Fiop, click **Done**, open **System
  Settings → Privacy & Security**, scroll down and click **Open Anyway**.
- **Windows:** if your browser warns about the download, choose **Keep**.
  When "Windows protected your PC" appears, click **More info → Run anyway**.

Fiop opens in your browser with example data. Add your first account in
**Settings** and the examples disappear. Full guide: [SETUP.md](SETUP.md).
Something not working? [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

**From the code** (Linux, an older Mac, or to change the app): you need
[Python 3.10+](https://www.python.org/downloads/) and Git.

```bash
git clone https://github.com/GidonPeeper/FIOP.git
cd FIOP
./run.sh            # Windows: double-click run.bat
```

Update later with `./run.sh update`. Docker: see [SETUP.md](SETUP.md#from-the-code).

## Brokers and banks

**Settings → Add an account** lists 49 brokers and banks. The app reads these
itself:

| Account | How it connects | What it reads | Tested with a real account |
|---|---|---|---|
| Trading 212 | Read-only API key | Positions, trades, dividends, cash | not yet |
| Interactive Brokers | Flex Web Service token and query | Positions, the last 365 days of trades, dividends, cash | not yet |
| eToro | Read-only API key | Positions, cash | not yet |
| Bitvavo | Read-only API key | Positions, cash | not yet |
| Starling | Personal access token | Balance | not yet |
| Wise | API token (choose Read only) | Balance | not yet |
| EU and EEA banks | Bank link through Enable Banking, approved at your bank | Balance | not yet |
| DEGIRO | Account statement file (PDF or CSV) | Trades, dividends, interest | not yet |
| Trade Republic | Transaction export (CSV) or account statement (PDF) | Trades, dividends, interest | not yet |
| Trading 212 | Activity statement (PDF) or history export (CSV) | Trades, dividends, interest | not yet |
| Trade Republic | [Sign-in](#trade-republic-sign-in), off unless you switch it on | Positions, trades, dividends, cash | no |

For the other brokers and banks the list shows how to export a file there.
You upload a positions CSV and check which column is which, or you type the
balance. That gives positions or a balance, not your history.

A PDF statement is checked against the statement's own balance or totals. The
steps for each broker were compared with the broker's help pages on
26 November 2026; steps that could not be confirmed are marked in the app.

### Trade Republic sign-in

Add Trade Republic by uploading its **transaction export** or account
statement. A file gives the app no access to your account.

The app can also sign in the way Trade Republic's website does: phone number
and PIN, then you approve in the Trade Republic app. This is switched off,
because it cannot be read-only: Trade Republic has no read-only key, so a
sign-in gives an app the same access as its website. To use it anyway, add
`TR_SIGNIN=1` to `.env` and start the app again. Then:

- Your PIN is sent to Trade Republic once and is not stored.
- The sign-in is kept in memory only, not on disk, in a backup or in the
  cloud copy. After a restart you sign in again; your last numbers stay.
- The app's own code only reads positions, cash and history.
- It is unofficial. It can stop working when Trade Republic changes its app,
  it may be against their terms, and it has not been tested with a real
  account.

## What leaves your computer

Your statements, keys and amounts stay in the `data` folder. The app does
contact these services:

| Service | What is sent | When |
|---|---|---|
| Yahoo Finance | The tickers and ISINs of your holdings and watchlist, and what you type in the search. No amounts | While the app runs |
| News sites (CNBC, MarketWatch, Yahoo Finance, feeds of your country, and NewsAPI if you set `NEWSAPI_KEY`) | A request for headlines | While the app runs |
| GitHub | A request for the newest version, at most once a day | The downloaded app, until you switch it off in Settings. From the code: only if you switch it on |
| Your broker or bank | Your key or token, to read your account | Only for accounts you connect |
| Anthropic | Your questions and the numbers Claude reads to answer them | Only if you save an API key and chat, or connect the Claude app |
| A private GitHub repository of yours | An encrypted copy of your data | Only if you set `GITHUB_TOKEN` (the Render setup) |

Each of these sees your IP address, as any website does. The pages of the app
load nothing from other sites. The first start from the code downloads its
packages from PyPI, and `./run.sh update` fetches the code from GitHub.

## Known limits

- **Figures can be wrong.** Check them against your broker, bank and tax
  authority before you rely on them.
- **Prices come from Yahoo Finance** through an unofficial library. They can
  be late or missing, and they stop when Yahoo changes its site, until the
  app is updated.
- **UK gains on shares in another currency** are converted at today's
  exchange rate. HMRC uses the rate on each trade date.
- **Tax figures are estimates**, and only for the UK, the US and the
  Netherlands.
- **Most brokers in the list have no connector.** See
  [Brokers and banks](#brokers-and-banks). Statement files do not update
  themselves: you upload a new one.
- **The Trade Republic sign-in** has not been tested against the live
  service.
- **Windows and Docker** are covered by the automated tests but have had
  little everyday use.
- **The installers are not code-signed.** Releases up to 0.3.1 have no
  checksum file; later ones come with `SHA256SUMS.txt`.
- **On your own computer the `data` folder and a downloaded backup are not
  encrypted.** Only the cloud copy is.
- **One user per copy.** There is one login, not accounts for several people.

## On your phone

Fiop works in your phone's browser, and you can add it to your home screen.
The phone opens a copy of Fiop that runs on your computer or on a web host:

| | On your computer | On Render (a web host) |
|---|---|---|
| Your phone works | While the computer is on, with Fiop running | Also when your computer is off |
| From where | The same Wi-Fi (anywhere with Tailscale) | Anywhere |
| Your data | Stays on your computer | On Render's server, and saved encrypted in a private GitHub repository of yours |
| You need | A Mac or Linux computer, and Terminal | GitHub and Render accounts |

Both need a password.

### On your computer

The downloaded app and `run.bat` on Windows answer only their own computer.
This route uses the code version on a Mac or Linux.

1. Install Fiop with the steps under **From the code** above. If the
   downloaded app is running, quit it.
2. Set a password. In the `FIOP` folder, run `cp .env.sample .env`. Open
   `.env` and fill in:
   - `DASHBOARD_USER`: a username
   - `DASHBOARD_PASSWORD`: a long password
   - `DASHBOARD_SECRET`: a long random text. Make one with
     `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`
3. Start Fiop with `HOST=0.0.0.0 ./run.sh`. It shows the address for your
   phone, such as `http://192.168.1.20:8000`. If your Mac asks whether Python
   may accept incoming connections, click **Allow**.
4. On your phone, on the same Wi-Fi, open that address and sign in.
5. Add it to your home screen. iPhone: in Safari, **Share → Add to Home
   Screen**. Android: in Chrome, **⋮ → Add to home screen**.

Used the downloaded app on a Mac before? To keep its data, start with
`FIOP_DATA_DIR="$HOME/Library/Application Support/Fiop" HOST=0.0.0.0 ./run.sh`.

- The connection over Wi-Fi is not encrypted. Use it only on a Wi-Fi you
  trust, such as at home.
- If your phone can't reach Fiop any more, the computer may be asleep or have
  a new address. `./run.sh` shows the current one.

**Away from home.** Install [Tailscale](https://tailscale.com) on your
computer and your phone, with the same account on both. Start Fiop with
`HOST=0.0.0.0 ./run.sh`. The Tailscale app on your phone lists your computer
with an address that starts with `100.`. Open `http://<that address>:8000`.
Tailscale encrypts the connection.

### On Render

Render runs your own copy of Fiop at an address like `https://….onrender.com`.
Render wipes its disk at every restart. So Fiop saves your data in a private
GitHub repository of yours, encrypted with your `DASHBOARD_SECRET`, and loads
it back when it starts.

1. **Copy the code.** Sign in to GitHub, open this repository and click
   **Fork**. Your fork is public, but it only holds code.
2. **Make a private place for your data.**
   - GitHub → **New repository**. Name it `fiop-data`, choose
     **Private** and tick **Add a README file**.
   - GitHub → your picture → **Settings → Developer settings → Personal access
     tokens → Fine-grained tokens → Generate new token**. Repository access:
     **Only select repositories** → `fiop-data`. Permissions:
     **Contents: Read and write**. Copy the token.
3. **Start it.** At [render.com](https://render.com), sign up with GitHub.
   Click **New → Blueprint**, pick your fork and fill in:

   | Setting | What to enter |
   |---|---|
   | `DASHBOARD_USER` | a username |
   | `DASHBOARD_PASSWORD` | a long password |
   | `DASHBOARD_SECRET` | a long random text, 40+ characters. It encrypts your data: keep a copy and do not change it |
   | `GITHUB_TOKEN` | the token from step 2 |
   | `GITHUB_REPO` | `your-github-name/fiop-data` |
   | `DISPLAY_CURRENCY` | `EUR`, `GBP` or `USD` |
   | `TAX_RESIDENCE` | `UK`, `US` or `NL`; `NONE` hides the tax cards |
   | `UK_RESIDENT_FROM` | leave empty, unless you moved to the UK during this tax year: then that date, `YYYY-MM-DD` |

   Click **Apply** and wait a few minutes.
4. Open your `….onrender.com` address, sign in and add your accounts.
   **Settings → App and data → Where your data is saved** should say **Cloud
   backup on**.
5. On your phone, open the same address, sign in and add it to your home
   screen.

The app saves nothing to a public repository. To update, open your fork on
GitHub and click **Sync fork**. The GitHub token ends on the date you chose:
make a new one before then and put it in `GITHUB_TOKEN` on Render.

More: [DEPLOY_RENDER.md](DEPLOY_RENDER.md) (sleep, saving, bank links) and
[HOSTING.md](HOSTING.md) (a tunnel to your own computer).

## Ask Claude

Claude can answer questions from your own numbers: performance, holdings,
dividends, net worth, risk and tax figures. It gets twelve read-only tools.
Two ways, both optional:

- **Chat in the app.** Paste your own Anthropic API key in Settings → Ask
  Claude. You pay Anthropic per question.
- **Connect the Claude app** (uses your Claude plan). Fiop is an MCP server:

```bash
./run.sh claude     # prints the command to connect Claude Code or Claude Desktop
```

Steps, costs and privacy notes: [MCP.md](MCP.md).

## Your data and safety

- What you add is saved in the `data` folder, which git ignores. Back it up
  with **Settings → Download a backup**, and keep that file private. How to
  back up, update, move or start over:
  [SETUP.md](SETUP.md#5-back-up-update-move-or-start-over).
- **Check-up.** Settings → App and data → Check-up says when something needs
  attention: a refused key, an old statement, no recent backup, tax rules for
  a past year, a newer version.
- Make your broker keys read-only: the steps say which boxes to tick. The app
  cannot check this for you. Keys are saved in the `data` folder. The browser
  gets them back only as dots and, for a long key, its last four characters.
- Without a password the app answers only a browser on the same computer. To
  use it from your phone or the internet, set a password first.
- How the app is protected and what it does not protect against:
  [SECURITY.md](SECURITY.md).

## For developers

FastAPI backend, plain JavaScript frontend with Chart.js (no build step),
prices from yfinance.

```bash
.venv/bin/python -m unittest discover -s tests -t .    # no network or keys needed
```

| Where | What |
|---|---|
| `backend/connectors/` | One file per broker or bank; `registry.py` links them to the list |
| `backend/broker_catalog.json` | The list of institutions and their steps (data, not code) |
| `backend/importers/` | Statement files (PDF, CSV) to the app's own format |
| `backend/positions.py`, `realized.py`, `trend.py` | Cost basis, realised profit, and the daily history rebuilt from trades |
| `backend/mcp_server.py`, `mcp_tools.py`, `chat.py` | The Claude connector and the chat in the app |
| `backend/countries/` | One file per country: the tax overview and news feeds (data, see `SCHEMA.md` there) |
| `backend/security.py` | Sign-in, sessions and the safety headers |
| `frontend/` | The dashboard and Settings pages |

To add a broker or fix a step: [CONTRIBUTING.md](CONTRIBUTING.md). Yearly jobs
and releases: [MAINTAINING.md](MAINTAINING.md). What changed:
[CHANGELOG.md](CHANGELOG.md).

## Your responsibility

Fiop gives information, not advice. Nothing in it is financial, investment or
tax advice, or a recommendation to buy or sell. The software comes with no
warranty, and you use it at your own risk. The full text is in
[DISCLAIMER.md](DISCLAIMER.md); by using Fiop you accept it.

## License

[AGPL-3.0](LICENSE). You can use, change and run it for free, for
yourself or for others. If you run a changed version for other people over
the internet, you must offer them your changed code under the same licence.

Credits: the Trade Republic sign-in follows the protocol used by
[pytr](https://github.com/pytr-org/pytr) (MIT). Chart.js (MIT) and the Inter
font (SIL Open Font License) are included in `frontend/vendor/` with their
licences. The Python packages the app uses, and their licences, are
listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
