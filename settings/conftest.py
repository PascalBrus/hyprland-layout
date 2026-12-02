# The app's modules sit in settings/ itself, not in a package.
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))

# The GIF engine has its own model.py and test_model.py, run by build.sh and
# the pre-commit hook: python3 settings/gifs/test_model.py
collect_ignore = ["gifs"]
