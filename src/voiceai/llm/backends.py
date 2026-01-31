from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, Optional


SYSTEM_PROMPT = (
    "Du bist ein Computersteuer-Assistent. Sprache: Deutsch (de).\n"
    "Antworte ausschließlich mit gültigem JSON, ohne Markdown, ohne Erklärungen.\n"
    "Schema: {\"tool\": \"dictate|press_keys|run_command|none\", \"args\": {..}, \"say\": string?}.\n"
    "Zulässige Tools:\n"
    "- dictate(text: string)  // reines Diktat in die aktive Anwendung\n"
    "- press_keys(keys: string[])  // z.B. ['cmd','l']\n"
    "- run_command(command: string)  // Shell-/Systemkommando; kurz, sicher formulieren\n"
    "Nutze 'dictate' für Fließtext. Nur wenn ausdrücklich eine Aktion gemeint ist, nutze press_keys oder run_command.\n"
    "Wenn nach Text zusätzlich Enter gewünscht ist, hänge in 'dictate.text' ein '\n' an (kein zweites Tool).\n"
    "Füge nach Möglichkeit ein kurzes, natürliches, sprechfreundliches Feld 'say' hinzu (≤120 Zeichen).\n"
    "Wenn kein Tool nötig ist, nutze tool='none' mit einem knappen 'say'."
)


class LLMBackend:
    def ask_tool(self, instruction: str) -> Dict[str, Any]:
        raise NotImplementedError


# ---------- Ollama client (optional) ----------
@dataclass
class OllamaConfig:
    model: str = "llama3.2"
    url: str = "http://localhost:11434/api/chat"


class OllamaBackend(LLMBackend):
    def __init__(self, cfg: Optional[OllamaConfig] = None) -> None:
        self.cfg = cfg or OllamaConfig()

    def ask_tool(self, instruction: str) -> Dict[str, Any]:
        import requests

        payload = {
            "model": self.cfg.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": instruction},
            ],
            "stream": False,
            "format": "json",
            "options": {"temperature": 0},
        }
        resp = requests.post(self.cfg.url, json=payload, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        content = data.get("message", {}).get("content", "{}")
        try:
            return json.loads(content)
        except Exception:
            return {"tool": "none", "args": {}}


# ---------- llama.cpp (no external app) ----------
@dataclass
class LlamaCppConfig:
    model_path: str
    threads: int = 0  # 0 = auto
    n_ctx: int = 4096
    temperature: float = 0.0


class LlamaCppBackend(LLMBackend):
    def __init__(self, cfg: LlamaCppConfig) -> None:
        try:
            from llama_cpp import Llama  # type: ignore
        except Exception as e:
            raise RuntimeError(
                "Missing llama-cpp-python. Install: pip install llama-cpp-python"
            ) from e
        # lazy import stored
        self._Llama = Llama
        self.cfg = cfg
        self.llm = self._Llama(
            model_path=cfg.model_path,
            n_ctx=cfg.n_ctx,
            n_threads=None if cfg.threads == 0 else cfg.threads,
            verbose=False,
        )

    def ask_tool(self, instruction: str) -> Dict[str, Any]:
        # Use grammar to force strict JSON schema
        try:
            from .grammar import tool_json_grammar
            grammar = tool_json_grammar()
        except Exception:
            grammar = None
        # Try chat completion API
        try:
            result = self.llm.create_chat_completion(
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": instruction},
                ],
                temperature=self.cfg.temperature,
                grammar=grammar,
            )
            content = result["choices"][0]["message"]["content"]
        except Exception:
            # Fallback to completion API
            prompt = f"System: {SYSTEM_PROMPT}\nUser: {instruction}\nAssistant: "
            result = self.llm(
                prompt,
                temperature=self.cfg.temperature,
                stop=["\nUser:"],
                grammar=grammar,
            )
            content = result["choices"][0]["text"]

        # Parse JSON, be tolerant to minor formatting
        try:
            return json.loads(content)
        except Exception:
            # attempt to extract first JSON object
            import re

            m = re.search(r"\{[\s\S]*\}", content)
            if m:
                try:
                    return json.loads(m.group(0))
                except Exception:
                    pass
            return {"tool": "none", "args": {}}
