"""
Lightweight event name constants.

WHY centralize strings: avoids typos when publishing/subscribing across agents.
"""

CHAT_REQUESTED = "chat.requested"
CHAT_COMPLETED = "chat.completed"
VOICE_RECEIVED = "voice.received"
MEMORY_UPDATED = "memory.updated"
AUTOMATION_INVOKED = "automation.invoked"
AGENT_MESSAGE = "agent.message"
UI_STATUS = "ui.status"
UI_ACTION_CARD = "ui.action_card"
OBSERVATION_LOGGED = "observation.logged"
WORKFLOW_SUGGESTION_ACCEPTED = "workflow.suggestion_accepted"

ALL_EVENT_TYPES = (
    CHAT_REQUESTED,
    CHAT_COMPLETED,
    VOICE_RECEIVED,
    MEMORY_UPDATED,
    AUTOMATION_INVOKED,
    AGENT_MESSAGE,
    UI_STATUS,
    UI_ACTION_CARD,
    OBSERVATION_LOGGED,
    WORKFLOW_SUGGESTION_ACCEPTED,
)
