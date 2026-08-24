import sys
from pathlib import Path

# Tests run against the app package as installed in the image.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
