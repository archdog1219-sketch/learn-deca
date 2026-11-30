"""First-run state: has the student finished setup, and where did their history come from?"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel


class Profile(BaseModel):
    onboarded: bool = False
    source: str | None = None
    tutor_style: str = "coach"


def _profile_path() -> Path:
    from learndeca.services.path_service import get_path_service

    return get_path_service().get_settings_file("sat_profile")


def load_profile() -> Profile:
    try:
        return Profile.model_validate_json(_profile_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Profile()


def save_profile(profile: Profile) -> None:
    path = _profile_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(profile.model_dump(), indent=2), encoding="utf-8")
