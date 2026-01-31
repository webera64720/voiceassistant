from __future__ import annotations

import json
import re
from dataclasses import dataclass
import time
from pathlib import Path
from typing import Any, Dict, Callable, Optional

import yaml

from .audio.segmenter import capture_segment
from .audio.feedback import beep
from .audio.stt import WhisperSTT
from .audio.hotword import contains_hotword
from .llm.backends import (
    LlamaCppBackend,
    LlamaCppConfig,
    OllamaBackend,
    OllamaConfig,
)
from .tools.typing import press_keys, type_text
from .tts.tts import TTSOptions, speak


@dataclass
class Settings:
    backend: str
    model: str
    model_path: str
    threads: int
    language: str
    sample_rate: int
    vad_aggressiveness: int
    silence_ms: int
    max_segment_ms: int
    max_type_chars: int
    hotword: str
    confirm_enter: bool
    confirm_non_dictation: bool
    allow_run_command: bool
    max_command_chars: int
    max_command_output_chars: int
    command_allowlist: list[str]
    tts_enabled: bool
    tts_rate: int
    tts_voice: str | None
    tts_engine: str
    tts_piper_voice: str | None
    beep_on_hotword: bool
    beep_freq: int
    beep_ms: int
    beep_volume: float

    @staticmethod
    def load(path: str | Path) -> "Settings":
        data = yaml.safe_load(Path(path).read_text())
        return Settings(**data)


def _safe_text(s: str, limit: int) -> str:
    s = s.replace("\r", "").replace("\t", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s[:limit]


def _is_yes(text: str) -> bool:
    t = text.lower()
    return any(w in t for w in ["ja", "okay", "ok", "mach", "bitte", "go", "yes"])


def _is_no(text: str) -> bool:
    t = text.lower()
    return any(w in t for w in ["nein", "abbrechen", "stop", "stopp", "no"]) and not _is_yes(t)


def _is_dangerous(cmd: str) -> bool:
    c = cmd.lower()
    bad = [
        " rm -rf ",
        " rm -r ",
        " shutdown",
        " reboot",
        " poweroff",
        " halt",
        " mkfs",
        " diskutil erase",
        " format ",
        " del /s",
        " rd /s /q",
        " netsh interface",
        " sudo ",
    ]
    return any(b in c for b in bad)


def _is_allowed_command(cmd: str, cfg: Settings) -> bool:
    if not cfg.command_allowlist:
        return True
    c = cmd.lstrip().lower()
    for p in cfg.command_allowlist:
        if c.startswith(p.lower()):
            return True
    return False


def _ask_allowlist_decision(
    cmd: str,
    stt: WhisperSTT,
    cfg: Settings,
    tts_opts: TTSOptions,
    callbacks: Optional[Dict[str, Callable[[str], None]]] = None,
) -> str:
    """Ask whether to allow temporarily or permanently. Returns 'temp', 'perm', or 'no'."""
    prompt = (
        "Dieses Kommando ist nicht erlaubt. Soll ich es temporär oder permanent erlauben? "
        "Sage 'temporär', 'permanent' oder 'nein'."
    )
    if cfg.tts_enabled:
        speak(prompt, tts_opts, blocking=True)
    if callbacks and callbacks.get("status"):
        try:
            callbacks["status"](f"confirm_prompt:{prompt}")
        except Exception:
            pass
    time.sleep(0.1)
    pcm = capture_segment(
        sample_rate=cfg.sample_rate,
        vad_aggressiveness=cfg.vad_aggressiveness,
        silence_ms=cfg.silence_ms,
        max_segment_ms=5000,
    )
    reply = stt.transcribe_pcm(pcm, sample_rate=cfg.sample_rate).lower()
    print(f"[allowlist] reply={reply}")
    if callbacks and callbacks.get("status"):
        try:
            callbacks["status"](f"confirm_reply:{reply}")
        except Exception:
            pass
    if any(w in reply for w in ["permanent", "dauerhaft", "immer", "speichern"]):
        return "perm"
    if any(w in reply for w in ["tempor", "einmal", "diesmal", "nur einmal", "nur diesmal"]):
        return "temp"
    if _is_yes(reply):
        # Treat plain 'ja' as temporary allow
        return "temp"
    return "no"


def _append_allowlist(cmd: str, cfg: Settings, config_path: str | Path = "configs/default.yml") -> None:
    """Append exact command to allowlist and persist to config."""
    try:
        # Update in-memory
        if cmd not in cfg.command_allowlist:
            cfg.command_allowlist.append(cmd)
        # Persist
        p = Path(config_path)
        data = yaml.safe_load(p.read_text())
        allow = data.get("command_allowlist") or []
        if cmd not in allow:
            allow.append(cmd)
            data["command_allowlist"] = allow
            p.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
    except Exception as e:
        print(f"[allowlist:persist:error] {e}")


def _ask_confirmation(
    prompt: str,
    stt: WhisperSTT,
    cfg: Settings,
    tts_opts: TTSOptions,
    callbacks: Optional[Dict[str, Callable[[str], None]]] = None,
) -> bool:
    if cfg.tts_enabled:
        # Block until TTS finishes so we don't capture our own voice
        speak(prompt + " Sag 'ja' oder 'nein'.", tts_opts, blocking=True)
    if callbacks and callbacks.get("status"):
        try:
            callbacks["status"](f"confirm_prompt:{prompt}")
        except Exception:
            pass
    # tiny settle time
    time.sleep(0.1)
    # capture quick response
    pcm = capture_segment(
        sample_rate=cfg.sample_rate,
        vad_aggressiveness=cfg.vad_aggressiveness,
        silence_ms=cfg.silence_ms,
        max_segment_ms=4000,
    )
    reply = stt.transcribe_pcm(pcm, sample_rate=cfg.sample_rate)
    print(f"[confirm] {reply}")
    if callbacks and callbacks.get("status"):
        try:
            callbacks["status"](f"confirm_reply:{reply}")
        except Exception:
            pass
    if _is_yes(reply):
        if cfg.tts_enabled:
            speak("Alles klar.", tts_opts)
        return True
    if cfg.tts_enabled:
        speak("Abgebrochen.", tts_opts)
    return False


def _execute_tool(
    call: Dict[str, Any],
    cfg: Settings,
    stt: WhisperSTT,
    tts_opts: TTSOptions,
    callbacks: Optional[Dict[str, Callable[[str], None]]] = None,
) -> str:
    tool = (call.get("tool") or "").strip()
    args = call.get("args") or {}
    say_text = (call.get("say") or "").strip()
    tts_opts = TTSOptions(
        engine=cfg.tts_engine,
        rate=cfg.tts_rate,
        voice=cfg.tts_voice,
        piper_voice=cfg.tts_piper_voice,
    )
    if tool in ("type_text", "dictate"):
        text = _safe_text(str(args.get("text", "")), cfg.max_type_chars)
        if not text:
            return "leer"
        if callbacks and callbacks.get("type"):
            try:
                callbacks["type"](text)
            except Exception:
                type_text(text)
        else:
            type_text(text)
        if cfg.tts_enabled:
            speak(say_text or "Okay.", tts_opts)
        return f"typed:{len(text)}"
    if tool == "press_keys":
        keys = args.get("keys") or []
        if not isinstance(keys, list) or not keys:
            return "no-keys"
        # optional confirmation for enter
        lowered = [str(k).lower() for k in keys]
        if cfg.confirm_enter and ("enter" in lowered or "return" in lowered):
            print("[safety] ENTER confirmation disabled in MVP; skipping.")
        if cfg.confirm_non_dictation:
            if not _ask_confirmation(
                f"Soll ich die Tastenkombination { '+'.join(lowered) } ausführen?",
                stt,
                cfg,
                tts_opts,
                callbacks,
            ):
                return "cancelled"
        if callbacks and callbacks.get("keys"):
            try:
                callbacks["keys"](lowered)
            except Exception:
                press_keys(lowered)
        else:
            press_keys(lowered)
        if cfg.tts_enabled:
            speak(say_text or "Okay.", tts_opts)
        return f"keys:{'+'.join(lowered)}"
    if tool == "run_command":
        cmd = _safe_text(str(args.get("command", "")), cfg.max_command_chars)
        if not cmd:
            return "empty-cmd"
        if not cfg.allow_run_command:
            if cfg.tts_enabled:
                speak("Kommandoausführung ist deaktiviert.", tts_opts)
            return "cmd-disabled"
        if not _is_allowed_command(cmd, cfg):
            print(f"[cmd:block] {cmd}")
            decision = _ask_allowlist_decision(cmd, stt, cfg, tts_opts, callbacks)
            if decision == "perm":
                _append_allowlist(cmd, cfg)
            elif decision == "temp":
                pass  # proceed once
            else:
                if cfg.tts_enabled:
                    speak("In Ordnung, ich führe es nicht aus.", tts_opts)
                return "cmd-blocked"
        prompt = f"Soll ich das Kommando ausführen: {cmd}?"
        if _is_dangerous(cmd):
            prompt = "Achtung, potentiell gefährlich. " + prompt
        if not _ask_confirmation(prompt, stt, cfg, tts_opts, callbacks):
            return "cancelled"
        import subprocess

        try:
            proc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
            out = proc.stdout or ""
            err = proc.stderr or ""
            out = out.strip()
            err = err.strip()
            code = proc.returncode
            if cfg.tts_enabled:
                speak("Kommando ausgeführt.", tts_opts)
            # Limit output for UI
            limit = max(512, int(getattr(cfg, "max_command_output_chars", 5000)))
            if err:
                err_display = (err[:limit] + ("… (truncated)" if len(err) > limit else ""))
                print(f"[cmd:stderr] {err_display}")
                if callbacks and callbacks.get("cmd_err"):
                    try:
                        callbacks["cmd_err"](err_display)
                    except Exception:
                        pass
            if out:
                out_display = (out[:limit] + ("… (truncated)" if len(out) > limit else ""))
                print(f"[cmd:stdout] {out_display}")
                if callbacks and callbacks.get("cmd_out"):
                    try:
                        callbacks["cmd_out"](out_display)
                    except Exception:
                        pass
            return f"cmd:{code}"
        except Exception as e:
            print(f"[cmd:error] {e}")
            if cfg.tts_enabled:
                speak("Fehler bei der Ausführung.", tts_opts)
            return "cmd-error"
    if cfg.tts_enabled and say_text:
        speak(say_text, tts_opts)
    return "ignored"


def create_runtime(config_path: str | Path = "configs/default.yml"):
    cfg = Settings.load(config_path)
    stt = WhisperSTT(model_name="small", language=cfg.language)
    tts_opts = TTSOptions(
        engine=cfg.tts_engine,
        rate=cfg.tts_rate,
        voice=cfg.tts_voice,
        piper_voice=cfg.tts_piper_voice,
    )
    if cfg.backend.lower() == "llama_cpp":
        backend = LlamaCppBackend(
            LlamaCppConfig(
                model_path=cfg.model_path,
                threads=cfg.threads,
            )
        )
    else:
        backend = OllamaBackend(OllamaConfig(model=cfg.model))
    return cfg, stt, backend, tts_opts


def process_instruction(
    instruction: str,
    cfg: Settings,
    stt: WhisperSTT,
    backend,
    tts_opts: TTSOptions,
    callbacks: Optional[Dict[str, Callable[[str], None]]] = None,
) -> str:
    if callbacks and callbacks.get("heard"):
        try:
            callbacks["heard"](instruction)
        except Exception:
            pass
    tool_json = backend.ask_tool(instruction)
    if callbacks and callbacks.get("llm"):
        try:
            callbacks["llm"](json.dumps(tool_json, ensure_ascii=False))
        except Exception:
            pass
    result = _execute_tool(tool_json, cfg, stt, tts_opts, callbacks)
    if callbacks and callbacks.get("exec"):
        try:
            callbacks["exec"](result)
        except Exception:
            pass
    return result


def voice_loop(
    cfg: Settings,
    stt: WhisperSTT,
    backend,
    tts_opts: TTSOptions,
    callbacks: Optional[Dict[str, Callable[[str], None]]] = None,
    stop_event: Optional[Any] = None,
) -> None:
    if callbacks and callbacks.get("status"):
        try:
            callbacks["status"]("ready")
        except Exception:
            pass
    if cfg.tts_enabled:
        speak("Hallo, ich bin bereit. Sag 'Hey Computer' und deinen Befehl.", tts_opts)
    triggered = False
    while True:
        try:
            if stop_event is not None and getattr(stop_event, "is_set", lambda: False)():
                break
            pcm = capture_segment(
                sample_rate=cfg.sample_rate,
                vad_aggressiveness=cfg.vad_aggressiveness,
                silence_ms=cfg.silence_ms,
                max_segment_ms=cfg.max_segment_ms,
            )
            text = stt.transcribe_pcm(pcm, sample_rate=cfg.sample_rate)
            if not text:
                continue
            print(f"[heard] {text}")
            if callbacks and callbacks.get("heard"):
                try:
                    callbacks["heard"](text)
                except Exception:
                    pass
            if not triggered:
                if contains_hotword(text):
                    triggered = True
                    print("[hotword] Listening for command…")
                    if callbacks and callbacks.get("status"):
                        try:
                            callbacks["status"]("hotword")
                        except Exception:
                            pass
                    if cfg.beep_on_hotword:
                        try:
                            beep(cfg.beep_freq, cfg.beep_ms, cfg.beep_volume, cfg.sample_rate)
                        except Exception:
                            pass
                continue
            # We are triggered: treat this as the command
            triggered = False
            instruction = text
            tool_json = backend.ask_tool(instruction)
            print(f"[llm] {json.dumps(tool_json, ensure_ascii=False)}")
            if callbacks and callbacks.get("llm"):
                try:
                    callbacks["llm"](json.dumps(tool_json, ensure_ascii=False))
                except Exception:
                    pass
            result = _execute_tool(tool_json, cfg, stt, tts_opts, callbacks)
            print(f"[exec] {result}")
            if callbacks and callbacks.get("exec"):
                try:
                    callbacks["exec"](result)
                except Exception:
                    pass
        except Exception as e:
            print(f"[voice_loop:error] {e}")
            if callbacks and callbacks.get("status"):
                try:
                    callbacks["status"](f"error:{e}")
                except Exception:
                    pass


def run_assistant(config_path: str | Path = "configs/default.yml") -> None:
    cfg, stt, backend, tts_opts = create_runtime(config_path)
    print("Voice Assistant ready. Say: 'Hey Computer' …")
    voice_loop(cfg, stt, backend, tts_opts)
