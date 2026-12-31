import sys
from pathlib import Path

_linux = Path(__file__).resolve().parent.parent
if str(_linux) not in sys.path:
    sys.path.insert(0, str(_linux))
