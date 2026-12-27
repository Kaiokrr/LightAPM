import os
import sys
import tempfile

os.environ.setdefault("LIGHTAPM_DATA", tempfile.mkdtemp(prefix="lightapm-tests-"))  # jamais les vraies stats
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
