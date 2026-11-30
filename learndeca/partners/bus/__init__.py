"""Message bus module for decoupled channel-agent communication."""

from learndeca.partners.bus.events import InboundMessage, OutboundMessage
from learndeca.partners.bus.queue import MessageBus

__all__ = ["MessageBus", "InboundMessage", "OutboundMessage"]
