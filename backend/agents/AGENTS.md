# Agents Module

AI agent infrastructure for LLM-powered processing.

## Quick Reference

- **Primary files**: `base.py`, `llm_provider.py`, `providers/`
- **Depends on**: `core/` (exceptions)
- **Used by**: `extractors/`, `query/`
- **Test location**: `tests/test_agents/`

## Key Patterns

- Factory pattern: `get_llm_provider()` returns configured LLM
- All agents extend `BaseAgent` with common context handling
- `AgentContext` carries user_id, session info, configuration
- `AgentResult` wraps outputs with metadata and errors
- Providers in `providers/` implement `LLMProvider` interface

## Entry Points

- `get_llm_provider()` - Factory for LLM provider (OpenAI, Ollama)
- `LLMProvider` - Abstract interface for LLM calls
- `BaseAgent` - Base class for all agents
- `AgentContext` - Context passed to agent methods
- `AgentResult` - Standardized result wrapper

## Common Tasks

### Get an LLM provider
```python
from backend.agents import get_llm_provider

llm = get_llm_provider()
response = await llm.complete(prompt="Extract entities from: ...")
```

### Create a custom agent
```python
from backend.agents import BaseAgent, AgentContext, AgentResult

class MyAgent(BaseAgent):
    async def process(self, context: AgentContext) -> AgentResult:
        llm = get_llm_provider()
        # ... implementation
        return AgentResult(data=result, success=True)
```

## Pitfalls

- Always handle `LLMProviderError` for API failures
- LLM provider is configured via env vars (OPENAI_API_KEY, etc.)
- Don't hardcode model names - use provider configuration
- JSON parsing from LLM responses may fail - always wrap in try/except

## Related

- `../extractors/AGENTS.md` - Uses agents for entity extraction
- `../query/AGENTS.md` - Uses agents for RAG responses
- `providers/` - LLM provider implementations
