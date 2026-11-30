"""Chat channels module with plugin architecture."""

from learndeca.partners.channels.base import BaseChannel
from learndeca.partners.channels.manager import ChannelManager

__all__ = ["BaseChannel", "ChannelManager"]
