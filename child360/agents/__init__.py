"""The five agents. Each listens for events and hands work to the others through the bus."""

from .forecasting import ForecastingAgent
from .health import HealthAgent
from .identity import IdentityAgent
from .profile import ChildProfileAgent
from .transition import TransitionAgent

AGENT_CLASSES = (IdentityAgent, HealthAgent, ChildProfileAgent, TransitionAgent, ForecastingAgent)


def build_agents(system):
    return [cls(system) for cls in AGENT_CLASSES]


__all__ = ["AGENT_CLASSES", "build_agents", "IdentityAgent", "HealthAgent", "ChildProfileAgent",
           "TransitionAgent", "ForecastingAgent"]
