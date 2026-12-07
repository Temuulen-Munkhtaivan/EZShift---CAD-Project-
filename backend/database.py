import os
from sqlalchemy import create_engine, String, ForeignKey
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy import BigInteger
# Connect to the SQLite database

# Use PostgreSQL on Render, SQLite locally
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///ezshift.db"
)

# Specify the PostgreSQL driver
if DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace(
        "postgresql://",
        "postgresql+psycopg2://",
        1
    )

# Create the database connection
if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False}
    )
else:
    engine = create_engine(DATABASE_URL)



# Base class for our database tables
class Base(DeclarativeBase):
    pass


# Employees table
class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(100))

# Shifts table
class Shift(Base):
    __tablename__ = "shifts"

    id: Mapped[int] = mapped_column(primary_key=True)

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employees.id")
    )

    date: Mapped[str] = mapped_column(String(10))
    start_time: Mapped[str] = mapped_column(String(5))
    end_time: Mapped[str] = mapped_column(String(5))


# Create the database tables
if __name__ == "__main__":
    Base.metadata.create_all(engine)
    print("EZShift database is ready!")

# User accounts for login and permissions
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)

    username: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    permission_role: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="employee"
    )

    employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employees.id"),
        unique=True,
        nullable=True
    )

class BusinessSettings(Base):
    __tablename__ = "business_settings"

    id: Mapped[int] = mapped_column(primary_key=True)

    theme: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="blue"
    )

class PasswordChange(Base):
    __tablename__ = "password_changes"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        primary_key=True
    )

    changed_at_ns: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False
    )
