# J.A.R.V.I.S. local setup

The page uses a local WebSocket bridge to send chat messages to LM Studio.

1. In LM Studio, load a model and start the local server. The default API URL is
   `http://localhost:1234/v1/chat/completions`.
2. From the repository root, install the bridge dependencies and start it:

   ```sh
   python -m pip install -r jarvis/requirements.txt
   python jarvis/server.py
   ```

   The bridge listens on `localhost:25566` and is limited to this computer.
3. In a separate terminal, serve the repository root:

   ```sh
   python -m http.server 8000
   ```

4. Open `http://localhost:8000/jarvis/`. Keep the Bridge field set to
   `localhost:25566`.

To use a different LM Studio URL or model name, set `LM_STUDIO_URL` or
`LM_STUDIO_MODEL` before starting `server.py`. The bridge sends chat messages
to `/v1/chat/completions` by default; if `LM_STUDIO_URL` ends in
`/v1/completions`, it sends a `prompt` and reads the completion response format.
