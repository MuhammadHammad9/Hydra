"""Test-only admin password and its hash (the weakest the board accepts, so a login costs 0.1 s).

A separate module, not conftest.py: the API tests also have a conftest module, and pytest keeps
only one module named `conftest` importable by name.
"""

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from admin_auth import MIN_ITERATIONS, hash_password  # noqa: E402

ADMIN_PASSWORD = "correct horse battery staple"
ADMIN_HASH = hash_password(ADMIN_PASSWORD, iterations=MIN_ITERATIONS)
