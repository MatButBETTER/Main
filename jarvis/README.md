# J.A.R.V.I.S. local network setup

The page connects to the FastAPI server over WebSockets. The server forwards
messages to LM Studio's OpenAI-compatible API and streams generated text to the
page as it arrives. No token or TLS certificate is required for use on a trusted
local network.

1. In LM Studio, load a model and start its local server. The default API URL is
   `http://localhost:1234/v1/chat/completions`.
2. From the repository root, install the server dependencies and start it:

   ```sh
   python -m pip install -r jarvis/requirements.txt
   python jarvis/server.py
   ```

   The server listens on `0.0.0.0:25566`, so other devices on your LAN can
   connect to it.
3. In a second terminal, serve the Jarvis page to your LAN:

   ```sh
   python -m http.server 8000 --bind 0.0.0.0 --directory jarvis
   ```

4. On another device on the same Wi-Fi/LAN, open
   `http://<server-lan-ip>:8000/` (for example, `http://192.168.1.50:8000/`).
   Set **SERVER IP:PORT** to `<server-lan-ip>:25566`.
5. Allow TCP ports `8000` and `25566` through the server computer's firewall
   for the private network. Do not configure router port forwarding.

This setup is unauthenticated and uses unencrypted WebSockets. Keep it limited
to a trusted local network; devices on that network can use the server.

To use a different LM Studio URL or model name, set `LM_STUDIO_URL` or
`LM_STUDIO_MODEL` before starting `server.py`. The server sends chat messages
to `/v1/chat/completions` by default; if `LM_STUDIO_URL` ends in
`/v1/completions`, it sends a `prompt` and reads the completion response format.
