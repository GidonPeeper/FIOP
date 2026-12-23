# Set up Fiop

Fiop runs on your own computer, and your data stays in one folder there. The
app has no code to trade or move money. It does fetch prices and news: the
README lists [what leaves your computer](README.md#what-leaves-your-computer).

## 1. Start it

### The app (easiest)

Download it for your computer:
[Mac with Apple silicon](https://github.com/GidonPeeper/FIOP/releases/latest/download/Fiop-Mac.dmg) ·
[Mac with Intel](https://github.com/GidonPeeper/FIOP/releases/latest/download/Fiop-Mac-Intel.dmg) ·
[Windows](https://github.com/GidonPeeper/FIOP/releases/latest/download/Fiop-Windows-Setup.exe).
On a Mac, Apple menu → About This Mac shows "Chip: Apple M…" for Apple silicon.
The app needs macOS 13 or newer (Intel Macs: macOS 15), or Windows 10 or 11.
On an older Mac, use [From the code](#from-the-code).

**Mac:** open the download, drag Fiop to Applications and open it from there.
The first time, the Mac says it can't check Fiop, because the app is not
signed by Apple. Click **Done**, open **System Settings → Privacy & Security**,
scroll down and click **Open Anyway**. You only do this once.

**Windows:** open the download to install Fiop. If your browser warns about
the file, choose **Keep**. When "Windows protected your PC" appears, click
**More info → Run anyway**. Fiop is then in the Start menu.

Fiop opens in your browser. While it runs you see its icon: in the Dock on a
Mac, by the clock on Windows. Click the icon to open Fiop again; quit it from
the icon's menu. Your data is kept in your own folder, separate from the app:

- Mac: `~/Library/Application Support/Fiop`
- Windows: `%APPDATA%\Fiop`

**Updates:** Fiop checks once a day whether a new version is out and shows a
download button in Settings → Version and updates. Install the new version
over the old one; your data stays. (To switch the check off, use the same
setting.)

### From the code

For Linux, or if you want to change the app. You need
[Python 3.10 or newer](https://www.python.org/downloads/) and
[Git](https://git-scm.com/downloads).

**Mac or Linux**, in Terminal:

```bash
git clone https://github.com/GidonPeeper/FIOP.git
cd FIOP
./run.sh
```

**Windows**: run the same `git clone` line, then double-click `run.bat` in the
folder.

The first start takes about a minute. Your browser then opens
http://127.0.0.1:8000. Next time, run `./run.sh` (or `run.bat`) again.
Stop it with Ctrl+C. Keep the Terminal window open while you use the app.

If `./run.sh` says the port is in use, the app is probably running already:
open the address it shows. To use another port (Mac and Linux):
`PORT=8001 ./run.sh`.

Prefer Docker? Copy `.env.sample` to `.env`, set `DASHBOARD_USER`,
`DASHBOARD_PASSWORD` and `DASHBOARD_SECRET` in it, run `docker compose up -d`
and open the same address. In Docker the app always asks for a login.

## 2. Add your accounts

You first see sample data. It disappears as soon as you add something of your
own. Open **Settings**:

| You use | What to do |
|---|---|
| Trading 212 | Add an account → Trading 212 → paste a read-only API key |
| Trade Republic | Add an account → Trade Republic → upload the **Transaction export** or the account statement. (A sign-in exists but is switched off, because it cannot be read-only: see [Trade Republic sign-in](README.md#trade-republic-sign-in)) |
| DEGIRO | **Statements → DeGiro**: upload the **Account statement** as PDF or CSV (all dates). Read in English, Dutch, German, French, Spanish, Italian, Portuguese, Czech and Polish |
| Interactive Brokers, eToro, Bitvavo, Starling, Wise | Add an account, then follow the steps shown |
| Another broker | Add an account → **Another broker or app** → upload its positions CSV, then check which column is which. This gives positions, not your history |
| Bank, savings and pension accounts | **Your finances**: type in the balance, and the interest rate if you know it |
| Loans, income, monthly payments, things you own | **Your finances**. Balances, loans and things you own make up your net worth (Net worth tab); income and payments your monthly cash flow (Income & tax tab) |

A new statement replaces the one you uploaded before, so always export all
dates. If you upload the wrong file, the app says which file it expected.

## 3. Make it yours (optional)

Open **Settings → App and data → Your country** and pick where you live. Your
country sets the tax rules on the Income & tax tab, the news, and which tax cards
show. The app then suggests a currency and time zone: press **Use these** to
take them, then **Save**.

The `.env` settings below are only the defaults until you choose in Settings.
To set them, copy `.env.sample` to `.env`, change what you need, then restart:

| Setting | What it does |
|---|---|
| `DISPLAY_CURRENCY` | `EUR`, `GBP` or `USD` |
| `TAX_RESIDENCE` | `UK`, `US` or `NL` for that country's tax tips; `NONE` hides the tax cards |
| `DASHBOARD_TZ` | your time zone, e.g. `Europe/Amsterdam`. It sets when "today" starts |

## 4. Ask Claude about your portfolio (optional)

Claude can answer questions from your own numbers, such as "how did my
portfolio do this month?". Run `./run.sh claude` for the command to connect
it, or copy it from **Settings → App and data**. Claude can only read.
Details: [MCP.md](MCP.md).

## 5. Back up, update, move or start over

Everything you add is in the `data` folder: statements, balances, keys and
your choices in Settings. Your login, if you set one, is in `.env`. Never
share either: they hold your statements and keys.

| To | Do this |
|---|---|
| Back up | **Settings → App and data → Back up and restore → Download a backup**. One file with your data and keys, not encrypted: keep it private. (Copying the `data` folder works too) |
| Restore | The same card: choose the backup file, check what it holds, confirm. Your current files are kept in a dated folder first |
| Update | Stop the app, run `./run.sh update` (Windows: `run.bat update`), start it again. Your data is not touched |
| Move to another computer | Download a backup here. Do step 1 on the new computer, then restore the backup there. Copy `.env` too if you set a login |
| Remove one account | **Settings → Connected accounts → ✕** for an account with a key or a link. For an uploaded DEGIRO, Trade Republic or Trading 212 statement: **Settings → App and data → Data files in use → Remove** |
| Start over with the examples | Stop the app, move everything out of `data` except the files with `.sample.` in their name, start it again |

## Good to know

- **Something wrong?** **Settings → App and data → Check-up** says what needs
  attention and what to do. More help: [TROUBLESHOOTING.md](TROUBLESHOOTING.md).
- **Prices** come from Yahoo Finance. A holding without a price is counted
  at what you paid.
- **Tax figures** are estimates, not tax advice.
- **What the app cannot do yet:** see [Known limits](README.md#known-limits).

## On your phone (optional)

Two ways, both free, with step-by-step instructions in the README under
[On your phone](README.md#on-your-phone):

- **On your computer:** your phone opens Fiop on your computer over your
  Wi-Fi. Your data stays on your computer, which must be on and awake.
- **On Render:** your own copy of Fiop runs online, so your phone works
  anywhere, even when your computer is off.
