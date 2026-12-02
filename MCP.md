# Ask Claude about your portfolio

Ask Claude about your money in plain language. Claude looks up the answer in
your own dashboard data. There are two ways, and both are optional:

1. **Chat in the app**, with your own Anthropic API key. You pay Anthropic per
   question (usually a few cents). See [Chat in the app](#chat-in-the-app).
2. **Connect the Claude app** (Claude Code, Claude Desktop or claude.ai). This
   uses your Claude plan (Pro or Max). Fiop is an **MCP server** (Model
   Context Protocol) for this. See [Set it up](#set-it-up).

A Claude Pro or Max plan can't be used for the chat inside Fiop: Anthropic
does not allow other apps to sign in with it. Use way 2 for that.

## Chat in the app

1. Go to [console.anthropic.com](https://console.anthropic.com) and sign up.
   This is separate from a Claude.ai account.
2. Under **Billing**, add some credit. $5 is plenty to start.
3. Under **API keys**, choose **Create key** and copy it (it starts with
   `sk-ant-`).
4. In Fiop, open **Settings → Ask Claude**, paste the key and choose
   **Save key**. The app checks the key with Anthropic first.
5. On the dashboard, choose **Ask Claude** (bottom right).

Good to know:

- **Cost.** Each answer shows what it cost. Opus 5.5 gives the best answers;
  Sonnet 5.5 costs about half; Haiku 5.5 is cheapest. Choose in Settings.
  You can never spend more than the credit you added (unless you turn on
  automatic top-ups).
- **Where the key lives.** In `data/claude.json` on your computer (never in
  the repository). On a host, it is in the encrypted cloud copy with your
  other data. A host can also set `ANTHROPIC_API_KEY` instead.
- **What is sent.** Your questions and the numbers Claude reads go to
  Anthropic under your own account. The conversation stays in your browser
  tab; the app stores none of it.
- **What Claude can do.** The same twelve read-only tools as below. It cannot
  trade or change anything.
- **Information, not advice.** Claude explains your numbers. It does not tell
  you to buy or sell, or what to do about your own tax.

## Before you connect: privacy

- **Claude can read your financial data**: holdings, balances, loans, income,
  budget and tax figures. It reads only when a question needs it.
- What Claude reads becomes part of your conversation, like text you type.
- **Read-only.** The tools cannot trade, move money, change settings, upload
  files or connect accounts.
- Until you add your own accounts, every answer uses the sample portfolio and
  says so.

## Questions you can ask

- How did my portfolio do this month? And this year?
- What are my 10 biggest positions? Which ones are losing money?
- How much did I get in dividends this year? What do I expect next year?
- What is my net worth? How much is left of my budget each month?
- How risky is my portfolio? Am I too concentrated in one stock or currency?
- What should I look at for tax before 5 April?
- What is the price of Nvidia? How did the S&P 500 do today?
- Give me a portfolio review. (Uses the built-in `portfolio_review` prompt.)

## Set it up

Start the app once first (`./run.sh`, see [SETUP.md](SETUP.md)), so everything
is installed.

**Shortcut (Mac or Linux):** run `./run.sh claude` in the folder. It prints
the commands below with your own path already filled in.

Otherwise, replace `/path/to/stock-overview` below with the full path of your
copy (run `pwd` inside the folder to see it).

### With the downloaded app

The app starts the connection itself. Settings → Ask Claude shows the exact
command for your computer. On a Mac it is:

```bash
claude mcp add stock-overview --scope user -- /Applications/Fiop.app/Contents/MacOS/Fiop --mcp
```

For Claude Desktop, use the same program and `--mcp` in the config below:
`"command": "/Applications/Fiop.app/Contents/MacOS/Fiop", "args": ["--mcp"]`
(Windows: `"C:\\Users\\you\\AppData\\Local\\Programs\\Fiop\\Fiop.exe"`), and no `env`.

### Claude Code

```bash
claude mcp add stock-overview --scope user \
  -e PYTHONPATH=/path/to/stock-overview \
  -- /path/to/stock-overview/.venv/bin/python -P -m backend.mcp_server
```

Check it with `claude mcp get stock-overview` (it should say **Connected**).
Remove it with `claude mcp remove stock-overview --scope user`.

### Claude Desktop

1. Open **Settings > Developer > Edit Config**. This opens
   `claude_desktop_config.json`
   (Mac: `~/Library/Application Support/Claude/`,
   Windows: `%APPDATA%\Claude\`).
2. Add this, with your own path:

   ```json
   {
     "mcpServers": {
       "stock-overview": {
         "command": "/path/to/stock-overview/.venv/bin/python",
         "args": ["-P", "-m", "backend.mcp_server"],
         "env": { "PYTHONPATH": "/path/to/stock-overview" }
       }
     }
   }
   ```

   On Windows the command is `C:\\path\\to\\stock-overview\\.venv\\Scripts\\python.exe`
   (JSON needs the double backslashes, in `PYTHONPATH` too).
3. Quit Claude Desktop completely and open it again.

If it does not connect, read the log: `~/Library/Logs/Claude/mcp-server-stock-overview.log`
(Windows: `%APPDATA%\Claude\logs`).

Both of these start the server on your own computer. They read your `data/`
folder directly; the web dashboard does not need to be running.

### A hosted copy (by URL)

Use this when your dashboard runs online (for example on Render). The
address is `https://<your dashboard>/mcp`. It stays off until you set a token.

1. Make a token: `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`
2. On your host, add the environment variable `MCP_TOKEN` with that token
   (on Render: the service's **Environment** page). Wait for the restart.
3. Connect:
   - **Claude Code**:

     ```bash
     claude mcp add --transport http stock-overview https://<your dashboard>/mcp \
       --header "Authorization: Bearer <your token>"
     ```

   - **claude.ai**: **Customize > Connectors > Add > Add custom connector**.
     Enter a name and the URL. Choose **No sign-in**. Under **Request headers**
     pick `authorization` and enter `Bearer <your token>` (with the space).
     Request headers are in beta and not every account has them yet. Without
     them, claude.ai cannot send the token: use Claude Code or Claude Desktop instead.

Keep the token secret: anyone who has it can read your data. To shut someone
out, change `MCP_TOKEN` and restart. The token must be at least 32 characters.
Your dashboard password is separate and is not used here.

## The tools

| Tool | What it answers |
|---|---|
| `get_portfolio_summary` | Value, cost, gains, dividends, interest, fees, total return, today's change, per account and sector |
| `list_holdings` | Your positions, largest first; filter by account or name, sort by gain or today's change |
| `get_performance` | Gain and return for today, this week/month/year, the last 30 days or 12 months, all time, or any dates |
| `get_realized_gains` | Profit or loss from what you sold, per account and per year |
| `get_income` | Dividends and interest per year and account, and the next 12 months' expected dividends |
| `get_net_worth` | Investments, cash, things you own and loans; your monthly budget |
| `get_risk_analysis` | Volatility, beta, Sharpe, drawdown, concentration, currencies, sectors, health score |
| `get_tax_overview` | UK tax-year figures, tax-loss candidates and money-saving tips (estimates, not advice) |
| `get_country_tax_overview` | How tax on investments works in your country: rules, figures, official sources, the date they were checked (general information, not advice) |
| `get_data_status` | Which accounts are connected, sample data or not, how fresh the prices are |
| `get_watchlist` | The shares you watch |
| `get_quote` | The price of any share, fund, index, currency or crypto, held or not: today's change, market open or closed, key facts, and what you hold of it |

Amounts are in the currency chosen in Settings unless you ask Claude for
another one (EUR, GBP or USD). Tax figures follow the country chosen in
Settings.

## Test it yourself

```bash
cd /path/to/stock-overview && .venv/bin/python -m backend.mcp_server
```

It waits quietly for Claude to talk to it. That means it works. Press Ctrl+C to stop.
