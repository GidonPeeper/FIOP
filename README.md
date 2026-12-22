# <img src="frontend/logo.svg" width="36" height="36" align="top" alt=""> Fiop: finances in one place

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-AGPL--3.0-blue)
![Runs locally](https://img.shields.io/badge/Runs-on%20your%20computer-0a7)
![MCP](https://img.shields.io/badge/Claude-MCP%20server-d97757)

All your investments in one place: every broker, your cash, and what it all
earns you. Open source, and it runs on your own computer.

- **Your data stays with you.** It lives in one folder on your computer.
  There is no account to create and no company server.
- **Read-only.** The app only reads: it has no code to trade or move money.
  You give it read-only keys or statement files, so it stores nothing that
  could.
- **Ask Claude (optional).** Chat in the app with your own Anthropic API key,
  or connect the Claude app, and ask "how did my portfolio do this month?"

![The Overview tab: portfolio value, total return and a performance chart](docs/screenshots/overview.png)

| Holdings | Analysis |
|---|---|
| ![Every position across brokers, with the day's change and unrealised gain](docs/screenshots/holdings.png) | ![A written summary, a health score, a correlation table and a stress test](docs/screenshots/analysis.png) |
| **Net worth** | **On a phone, in dark mode** |
| ![Net worth: assets and liabilities, and cash interest](docs/screenshots/money.png) | <img src="docs/screenshots/phone.png" width="300" alt="The Overview tab on a phone in dark mode"> |

All screenshots show the example data the app starts with.

## Start

Download the app and open it:

- [**Mac** with Apple silicon (M1 or newer, macOS 13+)](https://github.com/GidonPeeper/FIOP/releases/latest/download/Fiop-Mac.dmg)
- [**Mac** with an Intel processor, macOS 15+](https://github.com/GidonPeeper/FIOP/releases/latest/download/Fiop-Mac-Intel.dmg)
- [**Windows** 10 or 11](https://github.com/GidonPeeper/FIOP/releases/latest/download/Fiop-Windows-Setup.exe)

An older Mac, or Linux? Use the steps under **From the code** below.

Not sure which Mac you have? Apple menu → About This Mac: "Chip: Apple M…"
is Apple silicon.

The app isn't signed by Apple or Microsoft yet, so the first time your
computer asks if you trust it:

- **Mac:** open the download and drag Fiop to Applications, then open Fiop.
  When the Mac says it can't check Fiop, click **Done**, open **System
  Settings → Privacy & Security**, scroll down and click **Open Anyway**.
- **Windows:** if your browser warns about the download, choose **Keep**.
  When "Windows protected your PC" appears, click **More info → Run anyway**.

Fiop opens in your browser with example data. Add your first account in
**Settings** and the examples disappear. Fiop tells you when a new version is
out. Full guide: [SETUP.md](SETUP.md). Something not working?
[TROUBLESHOOTING.md](TROUBLESHOOTING.md).

**From the code** (Linux, or to change the app): you need
[Python 3.10+](https://www.python.org/downloads/) and Git.

```bash
git clone https://github.com/GidonPeeper/FIOP.git
cd FIOP
./run.sh            # Windows: double-click run.bat
```

Update later with `./run.sh update`.

## On your phone

Fiop works in your phone's browser, and you can add it to your home screen
like an app. The phone doesn't run Fiop itself: it opens a copy of Fiop that
runs on your computer or on a web host. Pick one:

| | On your computer | On Render (a web host) |
|---|---|---|
| Your phone works | While the computer is on and awake, with Fiop running | Always, even when your computer is off |
| From where | The same Wi-Fi as your computer (anywhere with Tailscale) | Anywhere |
| Your data | Stays on your computer | Runs on Render's server, and is saved encrypted in a private GitHub repository of yours |
| You need | A Mac or Linux computer, and Terminal | Free GitHub and Render accounts |
| Setup | About 10 minutes | About 30 minutes |

Both are free. Both use a password, so only you can open your Fiop.

### On your computer

The downloaded app only answers its own computer for now, and so does
`run.bat` on Windows. This route uses the code version on a Mac or Linux.

1. Install Fiop with the steps under **From the code** above. If the
   downloaded app is running, quit it.
2. Set a password. In Terminal, in the `FIOP` folder, run `cp .env.sample .env`.
   Open `.env` (on a Mac: `open -e .env`) and fill in:
   - `DASHBOARD_USER`: a username
   - `DASHBOARD_PASSWORD`: a long password
   - `DASHBOARD_SECRET`: a long random text. Make one with
     `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`

   Save the file.
3. Start Fiop with `HOST=0.0.0.0 ./run.sh`. It shows the address for your
   phone, such as `http://192.168.1.20:8000`. If your Mac asks whether Python
   may accept incoming connections, click **Allow**.
4. On your phone, on the same Wi-Fi, open that address and sign in.
5. Add it to your home screen. iPhone: in Safari, **Share → Add to Home
   Screen**. Android: in Chrome, **⋮ → Add to home screen**.

Used the downloaded app on a Mac before? To keep its data, start with
`FIOP_DATA_DIR="$HOME/Library/Application Support/Fiop" HOST=0.0.0.0 ./run.sh`.

How it works: your phone talks to Fiop on your computer, over your Wi-Fi.

- Keep the computer on, with Fiop running in its Terminal window. A laptop
  sleeps when you close the lid, and then your phone can't reach Fiop.
- The connection over Wi-Fi isn't encrypted. Only open Fiop this way on a
  Wi-Fi you trust, such as at home.
- If your phone can't reach Fiop any more, your router may have given the
  computer a new address. `./run.sh` shows the current one.

**Away from home.** Install [Tailscale](https://tailscale.com) (free for
personal use) on your computer and your phone, and sign in with the same
account on both. Start Fiop with `HOST=0.0.0.0 ./run.sh`. The Tailscale app on
your phone lists your computer with an address that starts with `100.`. Open
`http://<that address>:8000`. Tailscale encrypts the connection and the
address doesn't change, so this works at home too. Your computer still has
to be on.

### On Render

This is the setup Fiop's maker uses. Render runs your own copy of Fiop on its
server, day and night, at an address like `https://….onrender.com`. Render
wipes its disk at every restart. So Fiop saves your data in a private GitHub
repository of yours, encrypted with your `DASHBOARD_SECRET`, and loads it back
when it starts.

1. **Copy the code.** Sign in to GitHub, open this repository and click
   **Fork**. Your fork is public, but it only holds code.
2. **Make a private place for your data.**
   - GitHub → **New repository**. Name it `fiop-data`, choose
     **Private** and tick **Add a README file**.
   - GitHub → your picture → **Settings → Developer settings → Personal access
     tokens → Fine-grained tokens → Generate new token**. Repository access:
     **Only select repositories** → `fiop-data`. Permissions:
     **Contents: Read and write**. Choose a long expiry, then copy the token.
3. **Start it.** At [render.com](https://render.com), sign up with GitHub.
   Click **New → Blueprint**, pick your fork and fill in:

   | Setting | What to enter |
   |---|---|
   | `DASHBOARD_USER` | a username |
   | `DASHBOARD_PASSWORD` | a long password |
   | `DASHBOARD_SECRET` | a long random text, 40+ characters (a password manager can make one). It encrypts your data: keep a copy and never change it |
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
   screen (as in step 5 above).

Good to know:

- **Free plan.** Render gives 750 free hours a month: enough for one copy that
  is always on. Fiop keeps itself awake. Just after a restart it is slow for
  about 10 minutes.
- **Updates.** When a new version is out, open your fork on GitHub and click
  **Sync fork**. Render installs it within a few minutes; your data stays.
- **The GitHub token ends** on the date you chose. Before then, make a new one
  and paste it into `GITHUB_TOKEN` on the service's **Environment** page in
  Render.
- More details, such as bank links: [DEPLOY_RENDER.md](DEPLOY_RENDER.md).
  A tunnel to your own computer with your own web address:
  [HOSTING.md](HOSTING.md).

## What you get

| Tab | What it shows |
|---|---|
| **Overview** | Portfolio value, today's change, and total return split into unrealised gain, realised gain, dividends, interest and fees. A performance chart (1W to all time) you can compare with the S&P 500. A portfolio map: one block per holding, sized by its share of the portfolio and coloured green or red by today's change. Top movers, allocation, market indices and market news |
| **Holdings** | Every position, merged across brokers by ISIN, with a total. Closed positions, a watchlist and an earnings calendar |
| **Analysis** | A written summary, a health score, risk figures with an explanation, a stress test, a correlation table, a 10-year projection, and tools: trading costs at three brokers and a small-cap screener |
| **Income & tax** | Monthly cash flow (salary and other income, regular payments, what is left). Dividends and interest received and expected, and realised gains by year. Ways to save, UK tax-year figures, tax-loss checks for the UK, US and NL, and how tax on investments works in your country |
| **Net worth** | What you own and owe (investments, cash, savings, pensions, things you own, loans), and whether your cash earns the best rate you have |

On every tab, the search at the top looks up the price of any share, fund,
index, currency or crypto by name, ticker or ISIN: today's change, a chart,
key facts and what you hold of it. A link like `/#lookup=NVDA` opens it.

Opening a holding or a looked-up share also shows its key numbers for your own
analysis: P/E, forward P/E, EV/EBITDA, revenue, EBITDA, margins, return on
equity, growth, debt, cash, free cash flow, dividend yield and beta (for a fund:
yearly cost, returns and what it holds). Each has a ? that explains the number
in plain words.

## Make it yours

Choose these in **Settings**; they are saved with your data.

- **Your country.** 23 countries have a page on how tax on investments works
  there (gains, dividends, interest, funds, tax-free accounts, losses, what to
  report), each figure taken from the tax authority's own site with the date
  it was checked, plus news feeds in the local language. General
  information, not advice. The app's own tax calculations cover the UK, the
  US and the Netherlands.
- **Currency.** Amounts in euros, pounds or dollars.
- **Colours.** A base and a secondary colour, in light or dark. Whatever you
  pick is adjusted so text stays readable.

It also works on your phone: see [On your phone](#on-your-phone).

## Brokers and banks

Pick yours from a list of about 50 in **Settings → Add an account**. The app
shows the simplest way that works, with numbered steps.

| Way | Works for | What it reads |
|---|---|---|
| Read-only key | Trading 212, Interactive Brokers, eToro, Bitvavo, Starling, Wise | Positions, trades, dividends, cash |
| Statement file | DEGIRO, Trade Republic, Trading 212 | Full history, checked against the statement's own totals |
| Sign-in, off unless you switch it on | Trade Republic (unofficial and not read-only: see below) | Positions, cash, history |
| Bank link | EU banks through Enable Banking (free for personal use) | Balances |
| Positions file | Any other broker (CSV) | Positions |
| Typed balance | Any bank, savings or pension account | Balance |

The steps for each broker were checked against the broker's own help pages on
26 November 2026. Steps that could not be confirmed are marked in the app.

### Trade Republic sign-in

Add Trade Republic by uploading its **transaction export** or account
statement. A file gives the app no access to your account at all, and it
holds your full history.

The app can also sign in the way Trade Republic's own website does: phone
number and PIN, then you approve in the Trade Republic app. That is switched
off, because it cannot be read-only: Trade Republic has no public API and no
read-only key, so a sign-in gives an app the same access as its website. To
use it anyway, add `TR_SIGNIN=1` to `.env` and start the app again. Then:

- Your PIN is sent to Trade Republic once and never stored.
- The sign-in is kept in memory only: never on disk, in a backup or in the
  cloud copy. When the app restarts you sign in again; your last numbers stay.
- The app's own code only reads positions, cash and history.
- It is unofficial: it can stop working when Trade Republic changes its app,
  it may be against their terms, and it has not been tested with a real
  account yet.

## Ask Claude

Claude can answer questions from your own numbers: performance, holdings,
dividends, net worth, risk and tax figures. It gets twelve read-only tools and
nothing else, among them the price of any share and the tax overview for your
country. Two ways, both optional:

- **Chat in the app.** Paste your own Anthropic API key in Settings → Ask
  Claude. You pay Anthropic per question, usually a few cents.
- **Connect the Claude app** (uses your Claude Pro or Max plan). Fiop is an
  MCP server:

```bash
./run.sh claude     # prints the command to connect Claude Code or Claude Desktop
```

Steps, costs and privacy notes: [MCP.md](MCP.md).

## Your data and safety

- Everything you add is saved in the `data` folder, which git ignores. Back
  it up with **Settings → Download a backup**, and keep that file private.
  How to back up, update, move or start over:
  [SETUP.md](SETUP.md#5-back-up-update-move-or-start-over).
- **Check-up.** Settings → App and data → Check-up says when something needs
  attention and what to do: a refused key, an old statement, no recent
  backup, tax rules for a past year, a newer version.
- Broker keys must be read-only: the steps say which boxes to tick. The app
  cannot check that for you, so tick them. Keys are saved in the `data`
  folder and never sent back to the browser.
- The app stores nothing that can trade or move money, as long as your keys
  are read-only. The one way in that is not read-only, the
  [Trade Republic sign-in](#trade-republic-sign-in), is switched off and
  never stored.
- Without a password the app answers only your own computer. To use it from
  your phone or the internet, set a password first: see
  [On your phone](#on-your-phone).
- Prices come from Yahoo Finance and news from public news sites. The app
  asks them only for prices and headlines: your amounts and files stay on
  your computer. No AI service is needed; Claude is optional, and only the chat
  you start sends your numbers to Anthropic. Tax figures are
  estimates, not advice.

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
| `backend/positions.py`, `realized.py`, `trend.py` | Cost basis, realized profit, and the daily history rebuilt from trades |
| `backend/mcp_server.py`, `mcp_tools.py` | The Claude connector |
| `backend/chat.py` | Chat in the app (your own Anthropic API key), using the connector's tools |
| `backend/countries/` | One file per country: the tax overview and news feeds (data, see `SCHEMA.md` there) |
| `backend/lookup.py` | The price lookup |
| `backend/keynumbers.py` | Key numbers of a share or fund (P/E, EBITDA, margins...) |
| `backend/prefs.py` | Choices made in Settings: country, currency, time zone, colours |
| `frontend/` | The dashboard and Settings pages |

Statement files can also be converted from the command line, for example
`python -m backend.importers.degiro_pdf "Account.pdf" data/degiro_account.csv`.

Want to add a broker or fix a step? See [CONTRIBUTING.md](CONTRIBUTING.md).
Keeping the app right over the years (UK tax year, country pages, broker
steps, dependencies, releases): [MAINTAINING.md](MAINTAINING.md).

## Your responsibility

Fiop gives information, not advice. Nothing in it is financial, investment or
tax advice, or a recommendation to buy or sell. Figures can be wrong: check
them against your broker, bank and tax authority before you rely on them.
The software comes with no warranty, and you use it at your own risk. The
full text is in [DISCLAIMER.md](DISCLAIMER.md); by using Fiop you accept it.

## License

[AGPL-3.0](LICENSE). You can use, change and run it for free, for
yourself or for others. If you run a changed version for other people over
the internet, you must offer them your changed code under the same licence.

Credits: the Trade Republic sign-in follows the protocol used by
[pytr](https://github.com/pytr-org/pytr) (MIT). Chart.js (MIT) and the Inter
font (SIL Open Font License) are included in `frontend/vendor/` with their
licences. The Python packages the app uses, and their licences, are
listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
