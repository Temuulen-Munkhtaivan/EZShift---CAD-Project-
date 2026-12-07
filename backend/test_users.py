from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from database import Base, User


def test_user_account_database(tmp_path):

    # Create a temporary SQLite database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'users_test.db'}"
    )

    Base.metadata.create_all(test_engine)

    # Create a test manager account
    with Session(test_engine) as session:
        new_user = User(
            username="test_manager",
            password_hash="test-only-placeholder-hash",
            permission_role="manager"
        )

        session.add(new_user)
        session.commit()

    # Check that the account was saved
    with Session(test_engine) as session:
        saved_user = session.scalar(
            select(User).where(
                User.username == "test_manager"
            )
        )

        assert saved_user is not None
        assert saved_user.username == "test_manager"
        assert saved_user.permission_role == "manager"
        assert saved_user.employee_id is None

    test_engine.dispose()
