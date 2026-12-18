from __future__ import annotations

import re

import pytest


def test_ids_have_type_prefix_and_sortable_ulid() -> None:
    from dynamism.ids import new_id, new_ulid

    identifier = new_id("tsk")
    assert re.fullmatch(r"tsk_[0-9A-HJKMNP-TV-Z]{26}", identifier)
    assert new_ulid() < new_ulid()


def test_invalid_prefix_rejected() -> None:
    from dynamism.ids import new_id

    with pytest.raises(ValueError):
        new_id("toolong")


def test_config_refuses_public_bind() -> None:
    from dynamism.config import Settings

    with pytest.raises(ValueError):
        Settings(api_host="0.0.0.0", allow_network_exposure=False)


def test_config_allows_explicit_exposure() -> None:
    from dynamism.config import Settings

    settings = Settings(api_host="0.0.0.0", allow_network_exposure=True)
    assert settings.api_host == "0.0.0.0"


def test_config_rejects_bad_log_level(tmp_path) -> None:
    from dynamism.config import Settings

    with pytest.raises(ValueError):
        Settings(data_dir=tmp_path, log_level="LOUD")


def test_config_defaults_to_loopback(tmp_path) -> None:
    from dynamism.config import Settings

    settings = Settings(data_dir=tmp_path)
    assert settings.api_host == "127.0.0.1"
    assert settings.effective_database_url.startswith("sqlite:///")
