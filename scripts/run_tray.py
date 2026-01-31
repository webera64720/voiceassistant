#!/usr/bin/env python3
import sys
from pathlib import Path


def _add_src_to_path():
    here = Path(__file__).resolve().parent
    src = (here / ".." / "src").resolve()
    sys.path.insert(0, str(src))


def main():
    _add_src_to_path()
    from voiceai.ui.app import run

    sys.exit(run())


if __name__ == "__main__":
    main()

