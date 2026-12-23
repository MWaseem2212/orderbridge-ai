from alembic.config import Config
from alembic.script import ScriptDirectory

from backend.models.base import Base
from backend.models.document import OrderDocument
from backend.models.order import Order
from backend.models.user import User


def test_alembic_migration_history_has_single_head():
    config = Config("alembic.ini")
    scripts = ScriptDirectory.from_config(config)

    assert len(scripts.get_heads()) == 1
    assert len(list(scripts.walk_revisions())) == 13


def test_alembic_migration_history_has_expected_head():
    config = Config("alembic.ini")
    scripts = ScriptDirectory.from_config(config)

    assert scripts.get_current_head() == "d7e2a9c4b615"


def test_all_application_models_are_registered_in_metadata():
    assert set(Base.metadata.tables) == {
        "users",
        "orders",
        "order_documents",
    }


def test_user_role_constraint_matches_existing_migration():
    constraint_names = {
        constraint.name
        for constraint in User.__table__.constraints
    }

    assert "ck_users_role" in constraint_names


def test_order_model_is_registered():
    assert Order.__tablename__ == "orders"
    assert Order.__table__.metadata is Base.metadata


def test_document_model_is_registered():
    assert OrderDocument.__tablename__ == "order_documents"
    assert OrderDocument.__table__.metadata is Base.metadata
