from pathlib import Path
import sys

AKAR = str(Path(__file__).resolve().parent.parent)
if AKAR not in sys.path:
    sys.path.insert(0, AKAR)
