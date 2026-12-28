from dataclasses import dataclass, replace


@dataclass(frozen=True)
class AgentDefinition:
    agent_id: str
    display_name: str
    purpose: str
    allowed_tools: tuple[str, ...]
    enabled: bool = True


AGENT_DEFINITIONS = (
    AgentDefinition("main", "Main Assistant", "Conversation and task coordination.", ("system.get_time",)),
    AgentDefinition("research", "Research Agent", "Web research, evidence comparison and citations.", ("research.search_web", "browser.research_page", "workspace.search", "workspace.read_text")),
    AgentDefinition("browser", "Browser Agent", "Read-only public web page retrieval with source citations.", ("browser.research_page",)),
    AgentDefinition("desktop", "Desktop Agent", "Windows UI Automation and desktop control.", ()),
    AgentDefinition("vision", "Vision Agent", "Image, screenshot and video understanding.", ()),
    AgentDefinition("coding", "Coding Agent", "Project-scoped software development.", ("workspace.list", "workspace.search", "workspace.read_text", "workspace.create_text")),
    AgentDefinition("documents", "Documents Agent", "Document analysis and generation.", ("workspace.list", "workspace.search", "workspace.read_text", "workspace.read_document")),
    AgentDefinition("data_analyst", "Data Analyst", "Data cleaning, analysis and visualization.", ("workspace.list", "workspace.search", "workspace.read_text", "workspace.analyze_csv")),
    AgentDefinition("personal", "Personal Agent", "Tasks, reminders and calendar assistance.", ("tasks.list", "reminders.list", "reminders.create", "reminders.complete")),
    AgentDefinition("communication", "Communication Agent", "Email and messaging workflows.", ()),
    AgentDefinition("system", "System Agent", "System diagnostics and safe maintenance.", ("system.get_time", "system.get_overview", "workspace.list")),
    AgentDefinition("media", "Media Agent", "Music, video and local media control.", ()),
    AgentDefinition("smart_home", "Smart Home Agent", "Connected home device operations.", ()),
    AgentDefinition("security", "Security Agent", "Risk assessment and policy explanations.", ()),
    AgentDefinition("qa", "Quality Agent", "Testing and output verification.", ("workspace.search", "workspace.read_text")),
)


class AgentRegistry:
    def __init__(self) -> None:
        self._agents = {agent.agent_id: agent for agent in AGENT_DEFINITIONS}

    def list_agents(self) -> list[dict]:
        return [
            {
                "agent_id": agent.agent_id,
                "display_name": agent.display_name,
                "purpose": agent.purpose,
                "allowed_tools": list(agent.allowed_tools),
                "enabled": agent.enabled,
                "implementation_state": "TOOLS_ASSIGNED" if agent.allowed_tools else "MODEL_REASONING_ONLY",
            }
            for agent in self._agents.values()
        ]

    def get(self, agent_id: str) -> AgentDefinition | None:
        return self._agents.get(agent_id)

    def set_enabled(self, agent_id: str, enabled: bool) -> AgentDefinition | None:
        current = self._agents.get(agent_id)
        if current is None:
            return None
        updated = replace(current, enabled=enabled)
        self._agents[agent_id] = updated
        return updated

    def restore_enabled(self, enabled_agent_ids: list[str]) -> None:
        enabled = set(enabled_agent_ids) | {"main", "security"}
        for agent_id, current in tuple(self._agents.items()):
            self._agents[agent_id] = replace(current, enabled=agent_id in enabled)
