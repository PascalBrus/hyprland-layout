# The app's modules sit in settings/ itself, not in a package.
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
