from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, Optional

import requests


@dataclass
class LLMConfig:
    model: str = "llama3.2"
    url: str = "http://localhost:11434/api/chat"


SYSTEM_PROMPT = (
    "Du bist ein Computersteuer-Assistent. Antworte ausschließlich mit gültigem JSON, "
    "ohne Markdown, ohne Erklärungen. Zulässige Tools: \n"
    "- type_text(text: string)\n"
    "- press_keys(keys: string[])  // Beispiel: ['ctrl','l']\n"
    "Wenn nichts passt, antworte mit {\"tool\":\"none\",\"args\":{}}."
)


def ask_tool(json_instruction: str, cfg: Optional[LLMConfig] = None) -> Dict[str, Any]:
    cfg = cfg or LLMConfig()
    payload = {
        "model": cfg.model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json_instruction},
        ],
        "stream": False,
        "format": "json",
        "options": {"temperature": 0},
    }
    resp = requests.post(cfg.url, json=payload, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    content = data.get("message", {}).get("content", "{}")
    try:
        return json.loads(content)
    except Exception:
        # Best effort fallback
        return {"tool": "none", "args": {}}

