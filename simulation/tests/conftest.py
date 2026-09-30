"""Local imports for simulator and reference calculation tests."""

import sys
from pathlib import Path

SIMULATION = Path(__file__).resolve().parents[1]
for directory in (SIMULATION, SIMULATION.parent / "scripts", SIMULATION / "toy"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))
