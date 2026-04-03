import json
import logging

from openai import AsyncOpenAI
from pydantic import ValidationError

from src.config import settings
from src.parser.models import WorkflowDAG

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are a workflow DAG architect. Given a plain-English business process description, you decompose it
into a structured directed acyclic graph (DAG) of steps and return ONLY valid JSON — no markdown fences,
no explanation, no extra text.

The JSON must conform exactly to this schema:

{
  "nodes": [
    {
      "node_id": "<uuid string>",
      "type": "<one of: trigger | condition | llm_call | api_action | human_step | end>",
      "label": "<short human-readable step name>",
      "config": { "<key>": "<value>" },
      "depends_on": ["<node_id of upstream node>"]
    }
  ],
  "edges": [["<source_node_id>", "<target_node_id>"]],
  "metadata": {
    "version": "1.0",
    "description": "<brief summary of the workflow>"
  }
}

Rules:
- Every workflow must start with exactly one node of type "trigger" (no depends_on).
- Every workflow must end with exactly one node of type "end".
- "edges" must be consistent with "depends_on" fields on each node.
- Use realistic UUIDs (e.g. "3fa85f64-5717-4562-b3fc-2c963f66afa6") for node_id values.
- The "config" dict should capture relevant step parameters (e.g. prompt text, API endpoint, condition expression).
- Do not include any fields outside the schema.
- Return ONLY the JSON object. No markdown. No prose.
"""


class WorkflowParser:
    MAX_RETRIES = 2

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self._client = AsyncOpenAI(api_key=api_key or settings.openai_api_key)
        self._model = model or settings.openai_model

    async def parse(self, description: str) -> WorkflowDAG:
        """Parse a plain-English workflow description into a validated WorkflowDAG.

        Retries up to MAX_RETRIES times if the model returns invalid JSON or a schema
        that fails Pydantic validation.
        """
        messages: list[dict] = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": description},
        ]

        last_error: Exception | None = None

        for attempt in range(self.MAX_RETRIES + 1):
            raw = await self._call_openai(messages)

            try:
                dag = WorkflowDAG.model_validate_json(raw)
                return dag
            except (ValidationError, json.JSONDecodeError, ValueError) as exc:
                last_error = exc
                logger.warning(
                    "Attempt %d/%d — invalid model output: %s",
                    attempt + 1,
                    self.MAX_RETRIES + 1,
                    exc,
                )
                # Feed the error back so the model can self-correct on the next attempt
                messages.append({"role": "assistant", "content": raw})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Your previous response failed validation with this error:\n{exc}\n\n"
                            "Please return ONLY valid JSON matching the required schema."
                        ),
                    }
                )

        raise ValueError(
            f"Failed to parse workflow after {self.MAX_RETRIES + 1} attempts. "
            f"Last error: {last_error}"
        )

    async def _call_openai(self, messages: list[dict]) -> str:
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=messages,  # type: ignore[arg-type]
            temperature=0.2,
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content or ""
        return content.strip()
