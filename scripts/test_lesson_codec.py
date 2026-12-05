# The original module is stored losslessly in the local offline course archive.
import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0,str(_Path(__file__).resolve().parent))
from release_support import execute as _execute
_execute(globals())
