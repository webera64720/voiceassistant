#!/usr/bin/env python3
import os
import sys
from pathlib import Path


def _add_src_to_path():
    here = Path(__file__).resolve().parent
    src = (here / ".." / "src").resolve()
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))


def main():
    _add_src_to_path()
    from voiceai.assistant import run_assistant

    config = os.environ.get("VOICEAI_CONFIG", "configs/default.yml")
    run_assistant(config)


if __name__ == "__main__":
    main()

