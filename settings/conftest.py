"""Puts settings/ on the import path, so tests import the app's modules."""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
