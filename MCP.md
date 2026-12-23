# Ask Claude about your portfolio

Claude can look up answers in your own Fiop data. There are two ways, both
optional:

1. **Chat in the app**, with your own Anthropic API key. You pay Anthropic
   per question. See [Chat in the app](#chat-in-the-app).
2. **Connect the Claude app** (Claude Code, Claude Desktop or claude.ai),
   which uses your Claude plan. Fiop is an MCP server (Model Context
   Protocol) for this. See [Set it up](#set-it-up).

A Claude plan cannot be used for the chat inside Fiop: Anthropic does not
allow other apps to sign in with it. Use way 2 for that.

## Before you start: privacy

- **Claude can read your financial data**: holdings, balances, loans, income,
  budget and tax figures. It reads when a question needs it.
- Your questions and the numbers Claude reads go to Anthropic: under your own
  API key in the chat, or as part of your conversation in the Claude app.
- **Read-only.** The twelve tools cannot trade, move money, change settings,
  upload files or connect accounts.
- **Information, not advice.** Claude explains your numbers. It is told not
  to say what to buy, sell or hold.
- Until you add your own accounts, answers use the sample portfolio and say
  so.

## Chat in the app

1. Go to [console.anthropic.com](https://console.anthropic.com) and sign up.
   This is separate from a claude.ai account.
2. Under **Billing**, add some credit.
3. Under **API keys**, create a key and copy it (it starts with `sk-ant-`).
4. In Fiop, open **Settings → Ask Claude**, paste the key and choose
   **Save key**. The app checks the key with Anthropic first.
5. On the dashboard, choose **Ask Claude** (bottom right).

Good to know:

- **Cost.** Each answer shows what it cost. Choose the model in Settings:
  Opus 5.5 (the default), Sonnet 5.5 at about half the price, or Haiku 5.5,
  the cheapest.
- **Where the key is kept.** In `data/claude.json` on your computer. On a
  host it is in the encrypted cloud copy with your other data. A host can
  set `ANTHROPIC_API_KEY` instead.
- **The conversation** stays in your browser tab. The app does not save it.

## Questions you can ask

- How did my portfolio do this month? And this year?
- What are my 10 biggest positions? Which ones are losing money?
- How much did I get in dividends this year?
- What is my net worth? How much is left of my budget each month?
- How concentrated is my portfolio in one stock or currency?
- What is the price of Nvidia? How did the S&P 500 do today?
- Give me a portfolio review. (Uses the built-in `portfolio_review` prompt.)

## Set it up

Start the app once first (see [SETUP.md](SETUP.md)), so everything is
installed. The connector is still named `stock-overview`, the project's old
name.

### With the downloaded app

**Settings → Ask Claude** shows the exact command for your computer. On a
Mac it is:

```bash
claude mcp add stock-overview --scope user -- /Applications/Fiop.app/Contents/MacOS/Fiop --mcp
```

For Claude Desktop, use the same program with `--mcp` in the config below:
`"command": "/Applications/Fiop.app/Contents/MacOS/Fiop", "args": ["--mcp"]`
(Windows: `"C:\\Users\\you\\AppData\\Local\\Programs\\Fiop\\Fiop.exe"`), and
no `env`.

### From the code

On a Mac or Linux, run `./run.sh claude` in the folder. It prints the two
blocks below with your own path filled in. Otherwise replace `/path/to/FIOP`
with the full path of your copy (`pwd` in the folder shows it).

**Claude Code:**

```bash
claude mcp add stock-overview --scope user \
  -e PYTHONPATH=/path/to/FIOP \
  -- /path/to/FIOP/.venv/bin/python -P -m backend.mcp_server
```

Check it with `claude mcp get stock-overview`. Remove it with
`claude mcp remove stock-overview --scope user`.

**Claude Desktop:** open **Settings > Developer > Edit Config** and add this
to `claude_desktop_config.json`, then quit Claude Desktop and open it again:

```json
{
  "mcpServers": {
    "stock-overview": {
      "command": "/path/to/FIOP/.venv/bin/python",
      "args": ["-P", "-m", "backend.mcp_server"],
      "env": { "PYTHONPATH": "/path/to/FIOP" }
    }
  }
}
```

On Windows the command is `C:\\path\\to\\FIOP\\.venv\\Scripts\\python.exe`
(JSON needs the double backslashes, in `PYTHONPATH` too).

Both start the connector on your own computer. It reads your `data` folder
directly; the dashboard does not need to be running. To test it yourself:

```bash
cd /path/to/FIOP && .venv/bin/python -m backend.mcp_server
```

It waits quietly for Claude to talk to it. That means it works. Stop it with
Ctrl+C.

### A hosted copy (by URL)

For a copy that runs online, for example on Render. The address is
`https://<your dashboard>/mcp`. It stays off until you set a token.

1. Make a token: `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`
2. On your host, set `MCP_TOKEN` to that token (on Render: the service's
   **Environment** page) and wait for the restart.
3. Connect Claude Code:

   ```bash
   claude mcp add --transport http stock-overview https://<your dashboard>/mcp \
     --header "Authorization: Bearer <your token>"
   ```

   claude.ai can connect only if your account lets a custom connector send a
   request header: add the URL and the header `Authorization: Bearer <your
   token>`.

Anyone who has the token can read your data. To shut someone out, change
`MCP_TOKEN` and restart. The token must be at least 32 characters. Your
dashboard password is not used here.

## The tools

| Tool | What it answers |
|---|---|
| `get_portfolio_summary` | Value, cost, gains, dividends, interest, fees, total return, today's change, per account and sector |
| `list_holdings` | Your positions, largest first; filter by account or name, sort by gain or today's change |
| `get_performance` | Gain and return for today, this week, month or year, the last 30 days or 12 months, all time, or any dates |
| `get_realized_gains` | Profit or loss from what you sold, per account and per year |
| `get_income` | Dividends and interest per year and account, and the next 12 months' expected dividends |
| `get_net_worth` | Investments, cash, things you own and loans; your monthly budget |
| `get_risk_analysis` | Volatility, beta, Sharpe, drawdown, concentration, currencies, sectors, health score |
| `get_tax_overview` | UK tax-year figures, tax-loss candidates and ways to save (estimates, not advice) |
| `get_country_tax_overview` | How tax on investments works in your country: rules, figures, official sources, the date they were checked (general information, not advice) |
| `get_data_status` | Which accounts are connected, sample data or not, how fresh the prices are |
| `get_watchlist` | The shares you watch |
| `get_quote` | The price of a share, fund, index, currency or crypto, held or not: today's change, key facts, and what you hold of it |

Amounts are in the currency chosen in Settings unless you ask Claude for
another one (EUR, GBP or USD).
