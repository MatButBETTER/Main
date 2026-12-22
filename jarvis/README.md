# J.A.R.V.I.S. local and remote setup

The bridge listens on `0.0.0.0:25566` and requires an access token. LM Studio
stays on `localhost:1234`.

## Start the bridge

1. In LM Studio, load a model and start its local server. The default API URL is
   `http://localhost:1234/v1/chat/completions`.
2. Generate an access token:

   ```sh
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

3. Set `JARVIS_TOKEN` to that value, then install dependencies and start the
   bridge from the repository root:

   ```sh
   export JARVIS_TOKEN="paste-generated-token-here"
   python -m pip install -r jarvis/requirements.txt
   python jarvis/server.py
   ```

   In PowerShell, use `$env:JARVIS_TOKEN = "paste-generated-token-here"`
   instead. The bridge listens on port `25566` on all network interfaces.
4. For local testing, serve the repository root in another terminal with
   `python -m http.server 8000`, then open `http://localhost:8000/jarvis/`.
   Set the bridge host to `localhost:25566` and enter the access token.

## Use on your local network without a certificate

Leave `JARVIS_TLS_CERTFILE` and `JARVIS_TLS_KEYFILE` unset. On the computer
running Jarvis, serve the page to your LAN:

```sh
python -m http.server 8000 --bind 0.0.0.0 --directory jarvis
```

On another device on the same Wi-Fi/LAN, open
`http://<server-lan-ip>:8000/`, for example `http://192.168.1.50:8000/`.
Enter `<server-lan-ip>:25566` in the Bridge field and the same access token
used to start the bridge. Because the page is HTTP, it uses an unencrypted
`ws://` connection and needs no certificate.

Allow TCP ports `8000` and `25566` through the server computer's firewall for
the private network only. Do not configure router port forwarding for LAN use.

## Connect remotely

1. Forward router TCP port **25566** to port **25566** on the computer running
   Jarvis. Allow the same port through that computer's firewall. Do not forward
   LM Studio's port **1234**.
2. For an HTTPS-hosted Jarvis page, use a domain name pointing to your public IP
   and configure a trusted TLS certificate for that domain. Since you cannot
   forward ports 80/443, obtain the certificate using DNS-01 validation (or use
   an existing valid certificate). Set both certificate paths before starting
   the bridge:

   ```sh
   export JARVIS_TLS_CERTFILE="/path/to/fullchain.pem"
   export JARVIS_TLS_KEYFILE="/path/to/private-key.pem"
   ```

   In PowerShell, set the same variables with `$env:JARVIS_TLS_CERTFILE` and
   `$env:JARVIS_TLS_KEYFILE`.
3. On the HTTPS Jarvis page, enter `your-domain:25566` as the bridge host and
   the same access token. The page selects `wss://` automatically over HTTPS.

Without a trusted TLS certificate, the hosted HTTPS page cannot connect to a
plain `ws://` server. A raw WebSocket connection also sends its access token
unencrypted, so do not expose it publicly without TLS. A certificate must match
the domain name; using the raw public IP will not match a domain certificate.

Keep the access token private. The bridge refuses connections when no token is
configured or the supplied token is incorrect.

To use a different LM Studio URL or model name, set `LM_STUDIO_URL` or
`LM_STUDIO_MODEL` before starting `server.py`. The bridge sends chat messages
to `/v1/chat/completions` by default; if `LM_STUDIO_URL` ends in
`/v1/completions`, it sends a `prompt` and reads the completion response format.
