# Changelog

What changed for users, newest first. Downloads are on the
[releases page](https://github.com/GidonPeeper/FIOP/releases).

## Unreleased

Performance chart:

- A € / % switch. In %, your return leaves out money you put in or took
  out, so it compares fairly with an index. The four period figures follow it.
- Compare with seven indices: S&P 500, MSCI World, MSCI All Country World,
  Nasdaq 100, STOXX Europe 600, AEX and FTSE 100. Your choice is remembered.
- The comparison works with Return as well as Value, and a line under the
  headline says how far ahead or behind you are.
- The index now counts reinvested dividends, as your return does. Before, the
  S&P 500 line left them out.
- In Return, a shorter range (1M, 1Y) starts the line at zero, so it matches
  the headline figure.

## 0.4.0 (30 December 2026)

Safety:

- After five wrong passwords the login waits: one minute, then two, four, up
  to an hour.
- A login ends after a day without use, after a week at most, and when you
  sign out.
- Every page gets safety headers, and loads nothing from other sites.
- Without a password the app answers only a browser on the same computer. In
  Docker, and behind a proxy or tunnel, it asks for a login.
- The cloud copy of your data is saved to a private repository only.
- Trade Republic is added by file. The sign-in is off unless you set
  `TR_SIGNIN=1`, and it is kept in memory only.
- On Mac and Linux, files in the data folder can be read by your own user
  only.
- Names and links from statements and news are shown as text and cannot run
  as code in the page.
- In Docker the app runs as an ordinary user, not as root.
- A statement file made to stall the app, or to fill its memory, is refused
  in a moment. A file with `nan` or `inf` as a number is refused, not saved.
- A key or token is never sent on when a server redirects to another address.
- After you sign out, the Back button no longer shows your numbers.
- The sign-in page runs only its own scripts.
- Names in the CSV export cannot run as a formula in a spreadsheet.

Building and packages:

- Every Python package is pinned to one version with a checksum.
- Tests run on every push and pull request.
- Each new release comes with `SHA256SUMS.txt`, to check a download.
- The licences of other projects are listed in `THIRD_PARTY_NOTICES.md` and
  travel with the app.

Other:

- On Windows, files are saved as UTF-8, so a name with any letter can be
  saved and a backup opens on a Mac too.
- The Claude connector is called `fiop`. A connector you added under the old
  name keeps working.
- The backup download is called `fiop-backup`.
- A statement file that cannot be read is named on the dashboard.
- A Trading 212 key set on the server (`.env` or your host's settings) can be
  removed in Settings → Connected accounts.
- Each section of the dashboard keeps your place. Back from Settings, you are
  where you were. Tap the section you are on to go to its top.
- On a phone, a link to a part of Settings (such as the check-up) now lands
  there, also while the page is still loading.
- When the check-up finds something, a small link at the top of the dashboard
  and of Settings goes straight to it.
- A refused Trading 212 key is listed once in the check-up, with a link to
  Connected accounts.
- Pages are compressed once, and saving is faster on a host.
- The documentation says what leaves your computer, which connectors exist
  and what the known limits are.

## 0.3.1 (19 December 2026)

- The new Fiop logo as the app icon, in the menu bar, in the browser tab and
  on your phone's home screen, with a light version in light mode.
- "Finances In One Place" in small capitals next to the name.

## 0.3.0 (17 December 2026)

- A calmer layout with standard finance terms and clearer tabs.
- A portfolio map on the Overview: one block per holding, sized by value and
  coloured by today's change.
- One company is one holding, also when two brokers hold it under different
  listings (such as ASML in Amsterdam and New York).

## 0.2.0 (2 December 2026)

- Fiop as a downloadable app for Mac and Windows: no Python or Terminal
  needed.
- The app says when a new version is out, with a download button in Settings.
- Chat with Claude inside Fiop, with your own Anthropic API key.
- Fiop gives information, not advice: no fund picks or sell instructions.

## 0.1.0 (30 November 2026)

First public release, run from the code.

- Holdings from several brokers in one list, merged by ISIN, with prices from
  Yahoo Finance.
- Total return split into price gains, profit from selling, dividends,
  interest and fees.
- Dividends and interest per year, and what to expect in the next 12 months.
- Net worth, a monthly budget, and tax figures for the UK, the Netherlands
  and the US.
- A connection for Claude (MCP), to ask questions about your own portfolio.
