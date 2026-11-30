"""SAT Tutor hides Learn DECA features it does not use, by default."""

import pytest

from learndeca.modules import catalog

HIDDEN = [
    "books", "co-writer", "mastery", "partners", "reading",
    "calendar", "research", "visualize", "renderer-manim", "knowledge",
]
KEPT = ["core", "server", "web", "providers", "memory", "notebook", "questions", "solve", "parsing"]


@pytest.fixture(autouse=True)
def _defaults(monkeypatch):
    monkeypatch.delenv("SAT_ENABLE_ALL_MODULES", raising=False)
    monkeypatch.setattr(catalog, "selection", lambda: {})


@pytest.mark.parametrize("name", HIDDEN)
def test_unused_features_are_disabled_by_default(name):
    assert catalog.module_enabled(name) is False


@pytest.mark.parametrize("name", KEPT)
def test_study_features_stay_enabled(name):
    assert catalog.module_enabled(name) is True


def test_env_flag_restores_every_module(monkeypatch):
    monkeypatch.setenv("SAT_ENABLE_ALL_MODULES", "1")
    assert catalog.module_enabled("partners") is True


def test_explicit_selection_overrides_the_default(monkeypatch):
    monkeypatch.setattr(catalog, "selection", lambda: {"partners": True, "knowledge": True})
    assert catalog.module_enabled("partners") is True


def test_pruned_modules_have_no_manifest():
    assert "audio-overview" not in catalog.manifests()
    assert "video-lesson" not in catalog.manifests()
