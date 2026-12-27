from unittest.mock import MagicMock

import pytest
from pydantic import SecretStr, ValidationError
from sqlalchemy.exc import SQLAlchemyError

from autoheal.core.config import ConfigurationError, Settings
from autoheal.db import database, engine_for, healthy, sessions
from autoheal.db.ledger import Base


def test_database_config() -> None:
    secret = SecretStr("example-only-value")
    s = Settings(db_password=secret, mode="manual-approval")
    assert "db_password" not in s.public_config() and secret.get_secret_value() not in repr(s)
    with pytest.raises(ConfigurationError):
        engine_for(Settings(db_password=None))
    with pytest.raises(ConfigurationError):
        engine_for(s, testing=True)
    with pytest.raises(ValidationError):
        Settings(db_name="autoheal_test", db_test_name="autoheal_test")
    with pytest.raises(ValidationError):
        Settings(db_password=SecretStr(" " * 18))
    with database(s) as engine:
        assert engine.url.database == s.db_name and engine.url.password is None
        with sessions(engine).begin() as session:
            assert session.in_transaction()
    assert set(Base.metadata.tables) == {
        "transactions",
        "outcomes",
        "ingestion_runs",
        "ingestion_batches",
        "ingestion_records",
        "ingestion_quality_reports",
        "feature_definitions",
        "dataset_manifests",
        "feature_snapshots",
        "model_transitions",
        "training_evidence",
        "backend_journal",
    }


def test_health() -> None:
    engine = MagicMock()
    engine.connect.return_value.__enter__.return_value.scalar.return_value = 1
    assert healthy(engine)
    engine.connect.side_effect = SQLAlchemyError("offline")
    assert not healthy(engine)
