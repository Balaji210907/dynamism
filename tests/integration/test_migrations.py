from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, inspect, text


def test_upgrade_downgrade_upgrade(tmp_path: Path) -> None:
    from dynamism.db.migrate import current_revision, downgrade_database, upgrade_database

    url = f"sqlite:///{(tmp_path / 'migrate.db').as_posix()}"
    upgrade_database(url)
    first = current_revision(url)
    assert first is not None
    assert len(inspect(create_engine(url)).get_table_names()) > 10

    downgrade_database(url, "base")
    assert current_revision(url) is None

    upgrade_database(url)
    assert current_revision(url) == first


def test_foreign_keys_are_enforced(tmp_path: Path) -> None:
    from dynamism.config import Settings
    from dynamism.db.bootstrap import ensure_database
    from dynamism.db.session import init_engine, transaction

    settings = Settings(data_dir=tmp_path, database_url=f"sqlite:///{(tmp_path / 'fk.db').as_posix()}")
    ensure_database(settings)
    engine = init_engine(settings.effective_database_url)
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1

    import pytest
    from sqlalchemy.exc import IntegrityError

    from dynamism.db.models import Task

    with pytest.raises(IntegrityError), transaction() as session:
        session.add(
            Task(
                id="tsk_00000000000000000000000000",
                project_id="prj_missing",
                title="orphan",
            )
        )
