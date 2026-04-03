import os

# Provide a dummy key so OpenAI client initialisation does not raise during
# test collection (real calls are always mocked).
os.environ.setdefault("OPENAI_API_KEY", "test-key")
