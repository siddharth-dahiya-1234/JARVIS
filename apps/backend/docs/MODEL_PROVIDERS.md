# Model Providers

The first model router supports OpenAI, Anthropic, Google Gemini and local Ollama through a common text-completion interface.

## Configure credentials

From `apps/backend` with the virtual environment active:

```powershell
python scripts/set_provider_key.py
```

Select the provider and paste the key into the hidden prompt. The key is stored in the OS credential backend, not in the project database.

Ollama requires no cloud key. Install Ollama separately and pull a model, for example:

```powershell
ollama pull qwen2.5:7b
```

The suggested local model is only a default identifier; choose a model that fits the PC's RAM/VRAM.

## API

`POST /api/v1/chat`

```json
{
  "provider": "openai",
  "model": "gpt-4.1",
  "messages": [
    {"role": "system", "content": "You are JARVIS."},
    {"role": "user", "content": "Hello."}
  ]
}
```

The endpoint returns provider, model, text and provider usage metadata. Streaming, tool calling, policy-bound tool execution, conversation persistence and automatic fallback are follow-up implementation steps. Do not interpret this basic text endpoint as the completed agent brain.
