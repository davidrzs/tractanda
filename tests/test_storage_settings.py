import pytest

from opencommune.config import Settings


def test_raw_override_leaves_database_and_processed_data_unchanged(tmp_path):
    raw = tmp_path / "volume" / "raw"
    raw.mkdir(parents=True)
    config = Settings(
        _env_file=None,
        data_dir=tmp_path / "local",
        raw_data_dir=raw,
        database_url="sqlite:///local.db",
    )
    config.ensure_dirs()
    assert config.raw_dir == raw
    assert config.serving_db == tmp_path / "local" / "serving.db"
    assert config.database_url == "sqlite:///local.db"
    assert not (tmp_path / "local" / "raw").exists()


def test_missing_external_directory_fails_instead_of_creating_an_empty_archive(tmp_path):
    external = tmp_path / "unmounted" / "raw"
    config = Settings(_env_file=None, data_dir=tmp_path / "local", raw_data_dir=external)
    with pytest.raises(FileNotFoundError, match="RAW_DATA_DIR"):
        config.ensure_dirs()
    assert not external.exists()


def test_default_raw_directory_still_follows_data_dir(tmp_path):
    config = Settings(_env_file=None, data_dir=tmp_path, raw_data_dir=None)
    assert config.raw_dir == tmp_path / "raw"


def test_built_databases_move_to_scratch_dir_and_the_state_stays(tmp_path):
    config = Settings(_env_file=None, data_dir=tmp_path / "state", scratch_dir=tmp_path / "scratch")
    built = (config.serving_db, config.text_db, config.privacy_db, config.fulltext_db)
    assert {path.parent for path in built} == {tmp_path / "scratch"}
    # what cannot be built again stays: the answers, the passes and queues with their results
    assert config.process_db.parent == tmp_path / "state"
    assert config.text_dir.parent == config.privacy_dir.parent == tmp_path / "state"


def test_without_scratch_dir_the_built_databases_stay_in_data_dir(tmp_path):
    config = Settings(_env_file=None, data_dir=tmp_path)
    assert config.text_db == tmp_path / "text.db"
    assert config.fulltext_db == tmp_path / "fulltext.db"
