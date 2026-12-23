# Fiop on Render: the details

The steps to set it up are in the README under
[On Render](README.md#on-render). This page explains how it works after
that. The limits of Render's free plan named here are Render's and can
change: check [render.com](https://render.com).

## How saving works

Render wipes its disk on every restart and deploy. So what you add in the app
is encrypted and stored in your private data repository, as one file
(`data/vault.enc`) on a branch named `data-sync`, and loaded back at each
start.

- The key is worked out from `DASHBOARD_SECRET`, or from `DATA_KEY` if you
  set that. If you change it, the saved copy can no longer be opened.
- The repository must be private, and created with a README (GitHub cannot
  write to an empty repository). The file is encrypted, but its name and
  size can be read. The app asks GitHub first, and saves nothing to a
  repository that is public or that it cannot check.
- The branch keeps one commit, replaced on each save, so the repository does
  not grow.
- If GitHub cannot be reached at start-up, saving pauses, so older data does
  not overwrite newer data. It resumes once the copy can be read.
- Without `GITHUB_REPO` the app uses the repository it was deployed from. A
  fork is public, so nothing is saved then. If an older version saved your
  data in your fork, read
  [My data was in a public repository](TROUBLESHOOTING.md#my-data-was-in-a-public-repository).

Download a backup now and then (**Settings → Back up and restore**). It is
your own copy if the token ends or the secret is lost.

## Sleep and keep-alive

Render's free plan puts a service to sleep after 15 minutes without visits,
and waking takes about a minute. On Render the app asks for its own address
every 10 minutes, so it stays awake. `KEEPALIVE_SELF=0` turns that off.

- One service that is always awake uses about 744 of the 750 free hours a
  month. Keep only one free service awake.
- `/healthz` needs no login and returns no data. Its `up_minutes` keeps
  growing while the service has not slept.
- While the server wakes, the phone shows the last numbers it saved, marked
  "Updating…". Signing out clears them.
- If the service still sleeps, let something outside ask for
  `https://<your-service>.onrender.com/healthz` every 10 minutes: an uptime
  monitor, or the workflow in `.github/workflows/keep-alive.yml` (off by
  default; its first lines say how to switch it on).
- A paid plan does not sleep: change `plan: free` in `render.yaml`.

## More settings

Set these on the service's **Environment** page. What you choose in Settings
wins over the first three.

| Setting | What it does |
|---|---|
| `DISPLAY_CURRENCY` | `EUR`, `GBP` or `USD`: the currency the app opens in |
| `TAX_RESIDENCE` | `UK` (default), `US` or `NL`; anything else, such as `NONE`, hides the tax cards |
| `DASHBOARD_TZ` | Your time zone (default `Europe/London`) |
| `UK_RESIDENT_FROM` | The date you became UK resident, if during this tax year: `YYYY-MM-DD` |
| `DATA_KEY` | A separate key for the saved copy, in place of `DASHBOARD_SECRET` |
| `MCP_TOKEN` | Lets the Claude app connect by URL: see [MCP.md](MCP.md#a-hosted-copy-by-url) |
| `ANTHROPIC_API_KEY` | A key for the chat in the app, used when none is saved in Settings |
| `T212_<NAME>_API_KEY`, `T212_<NAME>_API_SECRET` | A Trading 212 account by setting, in place of adding it in the app. A name with `ISA` in it counts as tax-free |

Broker and bank keys are otherwise added in the app (**Settings → Add an
account**) and saved in the encrypted copy.

## Bank links (Enable Banking)

Balances of banks in the EEA can update on their own through
[Enable Banking](https://enablebanking.com). Enable Banking only sends you
back to an https address after you approve, so link banks from your
`….onrender.com` address, not from `http://localhost`.

1. In Enable Banking's Control Panel, register a **Production** application.
   As redirect URL use the one the app shows under **Settings → Add an
   account → your bank → Bank link**
   (`https://<your-service>.onrender.com/enablebanking/callback`).
2. Click **Activate by linking accounts** and approve your own accounts.
3. In Settings, enter the application ID and choose the downloaded `.pem`
   file. They are saved in the encrypted copy.
4. Pick the bank and press **Link**. On an iPhone the bank may send you back
   in Safari: the return page needs no login. Then reopen the app.

The app reads balances every 6 hours, because banks allow about four reads a
day. A link ends after the time the bank allows, often 90 or 180 days: the
check-up warns you, and you renew it in **Connected accounts**.

The application ID and key can also be settings: `ENABLEBANKING_APP_ID`, and
the `.pem` as a Render **Secret File** with
`ENABLEBANKING_KEY_FILE=/etc/secrets/<file name>` (or its text in
`ENABLEBANKING_PRIVATE_KEY`).
