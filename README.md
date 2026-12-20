# Family Agent for Home Assistant

A Home Assistant custom integration that adds **Robin** to Assist. It sends
transcribed requests to a dedicated Family Agent listener on your LAN, then
passes Robin’s reply back to Assist for speech. It works with Kiosk Satellite
and with Assist in the Home Assistant UI.

## Enable the runtime listener

Use the Family Agent runtime that includes `compose.assist.yaml`. Add these
variables to Robin’s existing private `.env` file.

| Variable | Value |
| --- | --- |
| `ASSIST_TOKEN` | A separate secret. Generate one with `openssl rand -hex 32`. |
| `ASSIST_BIND_IP` | The Docker host’s LAN IP that Home Assistant can reach. |
| `ASSIST_PORT` | Optional host port. Defaults to `3002`. |

Include `compose.assist.yaml` after your existing Compose files when deploying.
For a standalone installation, run this from the Family Agent checkout.

```sh
AGENT_ENV_FILE="/path/to/agent/.env" docker compose --env-file "/path/to/agent/.env" \
  -f compose.yaml -f compose.assist.yaml up -d --build api
```

On the existing Robin deployment, include `-f compose.lan.yaml` before
`-f compose.assist.yaml` so the API stays attached to the reverse proxy. Include
the Assist override on future redeploys. The listener is intended for Home
Assistant on the LAN. Keep port 3002 out of Cloudflare Tunnel and the public
reverse proxy. For plain HTTP, use a trusted network because the token and
transcripts travel over that connection.

## Install on Home Assistant

1. Copy `custom_components/family_agent` from this repository into
   `<Home Assistant config>/custom_components/family_agent` and restart Home
   Assistant.
2. Go to **Settings → Devices & services → Add integration**, search for
   **Family Agent**, then enter the LAN origin (for example
   `http://docker.local:3002`) and the same **Assist token**. The setup form
   checks the token without starting a conversation.
3. Under **Settings → Voice assistants**, add an assistant named **Robin** and
   select **Robin** as its conversation agent. Choose Whisper and Piper for
   local speech, or use the Nabu Casa speech engines. To route home-control
   phrases through Robin too, turn off **Prefer handling commands locally** for
   this assistant.
4. Open Assist in Home Assistant, choose **Robin**, and type a question. Verify
   that the turn appears under **Home Assistant voice** in the Family Agent web
   app.
5. On the kitchen tablet, open **Kiosk Satellite → Settings → Voice Satellite →
   Assistant**, then choose Robin for **Assistant 2**. Assign a distinct **Wake
   word 2** and try a spoken question. The existing pipeline can stay on
   **Assistant 1**.

The Family Agent runtime groups Assist requests into one Robin chat per day
using the Discord chat timezone. Signed-in family members can find these chats
using **Show all chats** in the web sidebar. Commands run with Robin’s
configured tool access. The tablet is a shared device, so voice turns carry no
Discord identity. With local speech engines, only the transcribed text goes to
Robin for Codex processing.

If Robin is taking longer than 25 seconds, Assist returns a short timeout
message. A turn that has started can finish in the web chat. The runtime drops
a turn that is still queued at that point.

## Speech for Robin's web chat

The integration exposes dedicated speech recognition and playback endpoints
using the Robin Assist pipeline's configured STT and TTS engines and voice.
Enable the runtime's `compose.voice.yaml` overlay and set `VOICE_HA_URL` to
the Home Assistant LAN origin. The speech endpoints use the same dedicated
`ASSIST_TOKEN` and accept streamed 16 kHz mono PCM or text for synthesis.
The browser sends only audio to the Robin runtime, which forwards it to the
configured speech provider. No Home Assistant access token is required.

## Compatibility

The integration uses Home Assistant’s conversation entity API. The initial
target is Home Assistant Core 2026.12.
