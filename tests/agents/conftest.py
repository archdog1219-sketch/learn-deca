"""The agent tests cover the full engine, so they run with every tool mounted (Learn DECA's lean tool list is tested in tests/sat)."""

import pytest


@pytest.fixture(autouse=True)
def _all_tools(monkeypatch):
    monkeypatch.setenv("DECA_ALL_TOOLS", "1")
