# Changelog

What changed for users, newest first. Downloads are on the
[releases page](https://github.com/GidonPeeper/FIOP/releases).

## Unreleased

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

Building and packages:

- Every Python package is pinned to one version with a checksum.
- Tests run on every push and pull request.
- Each new release comes with `SHA256SUMS.txt`, to check a download.
- The licences of other projects are listed in `THIRD_PARTY_NOTICES.md` and
  travel with the app.

Other:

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
