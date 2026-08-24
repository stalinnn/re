"""Voice lamp enclosure — forwarding shim.

This module and temp_display_enclosure.py were 77.6% identical and have been
collapsed into mechanical/enclosure.py. The three call sites expect
voice_lamp_enclosure.generate_enclosure(), so this shim preserves the signature
while routing to the parameterized implementation with the VOICE_LAMP descriptor.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mechanical.enclosure import generate_enclosure as _generate_enclosure
from tools.devices import VOICE_LAMP

CONTRACT_PATH = VOICE_LAMP.enclosure_contract_path


def generate_enclosure() -> dict:
    return _generate_enclosure(VOICE_LAMP)


if __name__ == "__main__":
    print(json.dumps(generate_enclosure(), ensure_ascii=False))
