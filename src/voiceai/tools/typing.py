from __future__ import annotations

import time
from typing import Iterable, List

from pynput.keyboard import Controller, Key


_KEY_MAP = {
    "enter": Key.enter,
    "return": Key.enter,
    "tab": Key.tab,
    "esc": Key.esc,
    "escape": Key.esc,
    "space": Key.space,
    "shift": Key.shift,
    "ctrl": Key.ctrl,
    "control": Key.ctrl,
    "alt": Key.alt,
    "option": Key.alt,
    "cmd": getattr(Key, "cmd", Key.cmd if hasattr(Key, "cmd") else Key.ctrl),
    "win": getattr(Key, "cmd", Key.ctrl),
    "meta": getattr(Key, "cmd", Key.ctrl),
    "up": Key.up,
    "down": Key.down,
    "left": Key.left,
    "right": Key.right,
    "backspace": Key.backspace,
    "delete": Key.delete,
}


def type_text(text: str, delay: float = 0.0) -> None:
    kb = Controller()
    for ch in text:
        kb.type(ch)
        if delay:
            time.sleep(delay)


def press_keys(keys: Iterable[str], hold: float = 0.05) -> None:
    kb = Controller()
    sequence: List[Key | str] = []
    for k in keys:
        kl = k.lower().strip()
        sequence.append(_KEY_MAP.get(kl, kl))
    # Press combo if multiple modifiers, else press sequentially
    if len(sequence) > 1:
        for k in sequence:
            kb.press(k)
        time.sleep(hold)
        for k in reversed(sequence):
            kb.release(k)
    elif sequence:
        kb.press(sequence[0])
        time.sleep(hold)
        kb.release(sequence[0])

