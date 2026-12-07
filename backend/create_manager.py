from getpass import getpass
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import Base, User, engine
from security import hash_password

# Make sure the users table exists
Base.metadata.create_all(bind=engine)

username = input("Manager username: ").strip()
password = getpass("Manager password: ")

if not username or len(password) < 12:
    print("Username is required and password must be at least 12 characters.")
else:
    with Session(engine) as db:
        existing = db.scalar(
            select(User).where(User.username == username)
        )

        if existing:
            print("Username already exists.")
        else:
            manager = User(
                username=username,
                password_hash=hash_password(password),
                permission_role="manager",
                employee_id=None
            )

            db.add(manager)
            db.commit()

            print("Manager account created successfully!")
