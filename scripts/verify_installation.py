"""Compatibility command. Implementation is in the readable merged sources."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from drawing import dispatch
if __name__ == '__main__':
    raise SystemExit(dispatch(['verify_installation.py', *sys.argv[1:]]))
