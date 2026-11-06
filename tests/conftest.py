import sys
from pathlib import Path

# Make all flat top-level packages importable regardless of invocation directory
sys.path.insert(0, str(Path(__file__).resolve().parent))
