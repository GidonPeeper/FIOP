# Your own web address, with the app on your computer

A Cloudflare Tunnel gives Fiop on your computer an https address you can open
from anywhere. Your data stays on your computer, and nothing can be reached
when the computer is off. For the simpler ways to use your phone, see
[On your phone](README.md#on-your-phone).

```
phone ──https──▶ Cloudflare ──tunnel──▶ cloudflared ──▶ http://localhost:8000
                 (login)                (your computer: the app and its data)
```

You need a Cloudflare account and a domain added to Cloudflare. The steps
below are for a Mac with Homebrew, and follow Cloudflare's own tools: check
their documentation if a step has changed.

1. Set the app's password. Copy `.env.sample` to `.env` and fill in
   `DASHBOARD_USER`, `DASHBOARD_PASSWORD` and `DASHBOARD_SECRET`. Through a
   tunnel the app shows nothing without a password.
2. Install the connector and make the tunnel:

   ```bash
   brew install cloudflared
   cloudflared tunnel login          # pick your domain in the browser
   cloudflared tunnel create fiop
   cloudflared tunnel route dns fiop fiop.YOURDOMAIN
   ```

3. Create `~/.cloudflared/config.yml`:

   ```yaml
   tunnel: fiop
   credentials-file: /Users/<you>/.cloudflared/<TUNNEL-ID>.json
   ingress:
     - hostname: fiop.YOURDOMAIN
       service: http://localhost:8000
     - service: http_status:404
   ```

4. Start the app and the tunnel. Do not use `HOST=0.0.0.0` here.

   ```bash
   ./run.sh                          # terminal 1
   cloudflared tunnel run fiop       # terminal 2
   ```

5. Optional, a second login in front of the app: in the Cloudflare Zero Trust
   dashboard, under **Access → Applications**, add a self-hosted application
   for `fiop.YOURDOMAIN` with a policy that allows only your email address.

`https://fiop.YOURDOMAIN` then shows the Cloudflare login (if you added one),
then the app's login.

**Without the app's password.** If Cloudflare Access guards the address, you
can set `ALLOW_NO_PASSWORD=1` and `ALLOWED_HOSTS=fiop.YOURDOMAIN` in `.env`
and leave `DASHBOARD_PASSWORD` empty. Anyone who gets past Cloudflare then
sees your data, so keeping the password is safer.
