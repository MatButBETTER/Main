# J.A.R.V.I.S. local network setup

The page connects to the FastAPI server over WebSockets. The server forwards
messages to LM Studio's OpenAI-compatible API and streams generated text to the
page as it arrives. No token or TLS certificate is required for use on a trusted
local network.

1. In LM Studio, load a model and start its local server. The default API URL is
   `http://localhost:1234/v1/chat/completions`.
2. From the repository root, install the dependencies once:

   ```sh
   python -m pip install -r jarvis/requirements.txt
   ```

3. Start both the Jarvis server and the web page server with one command:

   ```sh
   python jarvis/start.py
   ```

   Keep this terminal open; press Ctrl+C to stop both servers. The page server
   listens on port `8000`, and the Jarvis server listens on port `25566`.
   The page remembers the last server address in that browser's local storage.
4. On another device on the same Wi-Fi/LAN, open
   `http://<server-lan-ip>:8000/` (for example, `http://192.168.1.50:8000/`).
   Set **SERVER IP:PORT** to `<server-lan-ip>:25566`.
5. Allow TCP ports `8000` and `25566` through the server computer's firewall
   for the private network. Do not configure router port forwarding.

This setup is unauthenticated and uses unencrypted WebSockets. Keep it limited
to a trusted local network; devices on that network can use the server.

The **Listen** toggle uses the browser's speech-recognition API, listens for
"Jarvis", then sends the spoken command after a short pause. The **Speak**
toggle reads completed replies aloud. Speech recognition is not available in
every browser (it works best in Chrome and Edge, and is generally unavailable in
Firefox). Supported browsers may use an online recognition service, so microphone
audio may leave your local network. The last six chat messages are sent with
each request for context. The voice status line reports microphone activity,
detected speech, transcript results, and recognition errors.

To use a different LM Studio URL or model name, set `LM_STUDIO_URL` or
`LM_STUDIO_MODEL` before starting `server.py`. The server sends chat messages
to `/v1/chat/completions` by default; if `LM_STUDIO_URL` ends in
`/v1/completions`, it sends a `prompt` and reads the completion response format.
