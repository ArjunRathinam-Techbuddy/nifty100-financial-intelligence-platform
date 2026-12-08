"""Shared pytest fixtures for Nifty 100 test suite."""

import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


@pytest.fixture(scope="session")
def db_path() -> str:
    return "data/nifty100.db"
