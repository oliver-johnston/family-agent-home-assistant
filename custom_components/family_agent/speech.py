"""Speech-only bridge for the configured Family Agent connection."""

import asyncio
from hmac import compare_digest

from aiohttp import web
from homeassistant.components import stt, tts
from homeassistant.components.assist_pipeline.pipeline import async_get_pipelines
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

MAX_AUDIO_BYTES = 16_000 * 2 * 315
MAX_TEXT = 8_000


class SpeechView(HomeAssistantView):
    """Reuse the Robin Assist pipeline's speech engines without running an intent."""

    url = "/api/family_agent/speech/{operation}"
    name = "api:family_agent:speech"
    # Authentication is the existing dedicated LAN Assist token, not a general
    # Home Assistant access token. Only these fixed speech operations are exposed.
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._active_recognitions = 0

    def _pipeline(self, request: web.Request):
        authorization = request.headers.get("Authorization", "").encode()
        entry = next((entry for entry in self.hass.config_entries.async_entries(DOMAIN)
                      if entry.state == ConfigEntryState.LOADED and compare_digest(
                          authorization, f"Bearer {entry.data[CONF_TOKEN]}".encode()
                      )), None)
        if entry is None:
            raise web.HTTPUnauthorized()
        entity_id = er.async_get(self.hass).async_get_entity_id(
            "conversation", DOMAIN, entry.entry_id
        )
        pipelines = [pipeline for pipeline in async_get_pipelines(self.hass)
                     if pipeline.conversation_engine == entity_id]
        pipeline = next((pipeline for pipeline in pipelines if pipeline.name == "Robin"),
                        pipelines[0] if pipelines else None)
        if pipeline is None or not pipeline.stt_engine or not pipeline.tts_engine:
            raise web.HTTPServiceUnavailable(text="Robin speech pipeline unavailable")
        return pipeline

    async def get(self, request: web.Request, operation: str) -> web.Response:
        if operation != "health":
            raise web.HTTPNotFound()
        self._pipeline(request)
        return web.json_response({"service": "family-agent-speech"})

    async def post(self, request: web.Request, operation: str) -> web.Response:
        pipeline = self._pipeline(request)
        if operation == "stt":
            return await self._recognize(request, pipeline)
        if operation == "tts":
            return await self._speak(request, pipeline)
        raise web.HTTPNotFound()

    async def _recognize(self, request: web.Request, pipeline) -> web.Response:
        provider = stt.async_get_speech_to_text_entity(self.hass, pipeline.stt_engine)
        metadata = stt.SpeechMetadata(
            language=pipeline.stt_language or pipeline.language,
            format=stt.AudioFormats.WAV,
            codec=stt.AudioCodecs.PCM,
            bit_rate=stt.AudioBitRates.BITRATE_16,
            sample_rate=stt.AudioSampleRates.SAMPLERATE_16000,
            channel=stt.AudioChannels.CHANNEL_MONO,
        )
        if provider is None or not provider.check_metadata(metadata):
            raise web.HTTPServiceUnavailable(text="Speech recognition unavailable")
        if self._active_recognitions >= 4:
            raise web.HTTPTooManyRequests()

        async def audio():
            size = 0
            async for chunk in request.content.iter_chunked(4096):
                size += len(chunk)
                if size > MAX_AUDIO_BYTES:
                    raise web.HTTPRequestEntityTooLarge(max_size=MAX_AUDIO_BYTES, actual_size=size)
                yield chunk

        self._active_recognitions += 1
        try:
            async with asyncio.timeout(330):
                result = await provider.internal_async_process_audio_stream(metadata, audio())
            if result.result != stt.SpeechResultState.SUCCESS or not result.text:
                raise web.HTTPUnprocessableEntity(text="No speech recognized")
            return web.json_response({"text": result.text})
        except TimeoutError as error:
            raise web.HTTPGatewayTimeout() from error
        finally:
            self._active_recognitions -= 1

    async def _speak(self, request: web.Request, pipeline) -> web.Response:
        try:
            data = await request.json()
        except ValueError as error:
            raise web.HTTPBadRequest() from error
        text = data.get("text") if isinstance(data, dict) else None
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
            raise web.HTTPBadRequest(text="Invalid text")
        options = {"preferred_format": "mp3"}
        if pipeline.tts_voice:
            options["voice"] = pipeline.tts_voice
        media_id = tts.generate_media_source_id(
            self.hass, text.strip(), engine=pipeline.tts_engine,
            language=pipeline.tts_language or pipeline.language, options=options, cache=False,
        )
        try:
            async with asyncio.timeout(60):
                extension, audio = await tts.async_get_media_source_audio(self.hass, media_id)
        except TimeoutError as error:
            raise web.HTTPGatewayTimeout() from error
        if extension != "mp3" or not audio:
            raise web.HTTPBadGateway(text="No speech audio")
        return web.Response(body=audio, content_type="audio/mpeg", headers={"Cache-Control": "no-store"})
