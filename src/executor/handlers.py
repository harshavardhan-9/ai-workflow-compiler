import time
import httpx
from string import Template
from typing import Any, Dict
from openai import AsyncOpenAI
from src.config import settings
from src.parser.models import WorkflowNode, NodeType
from src.executor.models import StepResult, ExecutionStatus

# Lazily-initialised so tests can import this module without a real API key.
_openai_client: AsyncOpenAI | None = None


def _get_openai_client() -> AsyncOpenAI:
    global _openai_client
    if _openai_client is None:
        _openai_client = AsyncOpenAI()
    return _openai_client

def safe_eval(expr: str, context: Dict[str, Any]) -> Any:
    # Safely evaluate a condition expression without builtins
    return eval(expr, {"__builtins__": {}}, context)

async def execute_node(node: WorkflowNode, run_context: Dict[str, Any]) -> StepResult:
    start_time = time.time()
    result = StepResult(node_id=node.node_id, status=ExecutionStatus.completed)

    try:
        if node.type == NodeType.trigger or node.type == NodeType.end:
            result.output = None

        elif node.type == NodeType.llm_call:
            prompt_template = node.config.get("prompt", "")
            prompt = Template(prompt_template).safe_substitute(**run_context)

            if settings.openai_api_key == "mock":
                prompt_preview = prompt[:80].replace("\n", " ")
                result.output = f"[Mock response for: {prompt_preview}]"
            else:
                model = node.config.get("model", "gpt-4o")
                response = await _get_openai_client().chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": prompt}],
                )
                result.output = response.choices[0].message.content

        elif node.type == NodeType.api_action:
            url = node.config.get("url", "")
            method = node.config.get("method", "GET").upper()
            payload = node.config.get("payload", {})
            
            # Sub payload values from run_context if they are strings (simple substitution)
            # For a more robust solution, we might render using jinja or similar
            subbed_payload = {}
            for k, v in payload.items():
                if isinstance(v, str):
                    subbed_payload[k] = Template(v).safe_substitute(**run_context)
                else:
                    subbed_payload[k] = v
                    
            async with httpx.AsyncClient() as client:
                if method == "POST":
                    resp = await client.post(url, json=subbed_payload)
                else:
                    resp = await client.get(url, params=subbed_payload)
                resp.raise_for_status()
                try:
                    result.output = resp.json()
                except Exception:
                    result.output = resp.text

        elif node.type == NodeType.condition:
            expression = node.config.get("expression", "False")
            
            # Sub the expression string. E.g., context['temperature'] > 30 
            # Or the expression itself represents python code checking variables.
            eval_result = safe_eval(expression, run_context)
            result.output = bool(eval_result)

        elif node.type == NodeType.human_step:
            result.status = ExecutionStatus.waiting
            result.output = {"message": "Waiting for human review"}

    except Exception as e:
        result.status = ExecutionStatus.failed
        result.error = str(e)

    end_time = time.time()
    result.duration_ms = (end_time - start_time) * 1000.0

    return result
