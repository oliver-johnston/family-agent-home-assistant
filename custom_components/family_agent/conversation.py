"""Expose Robin as a Home Assistant conversation agent."""

from typing import Literal

from homeassistant.components import conversation
from homeassistant.components.conversation import AssistantContent
from homeassistant.const import MATCH_ALL
from homeassistant.core import HomeAssistant
from homeassistant.helpers import intent
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import AssistConfigEntry
from .client import AssistError

_SPOKEN_ERRORS = {
    "busy": "Robin is already answering a request. Please try again in a moment.",
    "invalid_auth": "Home Assistant needs its connection to Robin updated.",
    "reply_timeout": "Robin didn't reply in time. Check the Home Assistant voice chat in Robin's web app.",
    "agent_failed": "Robin couldn't finish that request.",
    "cannot_connect": "I couldn't connect to Robin.",
}


async def async_setup_entry(
    hass: HomeAssistant, entry: AssistConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Register the conversation agent."""
    async_add_entities([RobinConversation(entry)])


class RobinConversation(conversation.ConversationEntity):
    """Forward Assist utterances to the Family Agent runtime."""

    _attr_name = "Robin"
    _attr_supported_features = conversation.ConversationEntityFeature.CONTROL

    def __init__(self, entry: AssistConfigEntry) -> None:
        self._attr_unique_id = entry.entry_id
        self._client = entry.runtime_data

    @property
    def supported_languages(self) -> list[str] | Literal["*"]:
        """Use the language selected in Assist."""
        return MATCH_ALL

    async def _async_handle_message(
        self, user_input: conversation.ConversationInput, chat_log: conversation.ChatLog
    ) -> conversation.ConversationResult:
        """Pass the Assist session ID so Robin can handle follow-ups."""
        try:
            speech = await self._client.async_ask(
                user_input.text, chat_log.conversation_id, user_input.language
            )
        except AssistError as err:
            response = intent.IntentResponse(language=user_input.language)
            response.async_set_error(
                intent.IntentResponseErrorCode.UNKNOWN,
                _SPOKEN_ERRORS.get(str(err), _SPOKEN_ERRORS["cannot_connect"]),
            )
            return conversation.ConversationResult(
                response=response, conversation_id=chat_log.conversation_id
            )

        chat_log.async_add_assistant_content_without_tools(
            AssistantContent(agent_id=self.entity_id, content=speech)
        )
        return conversation.async_get_result_from_chat_log(user_input, chat_log)
