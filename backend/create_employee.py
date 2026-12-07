from getpass import getpass
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import Employee, User, engine
from security import hash_password

# Only run this setup script against our local SQLite database
if engine.url.get_backend_name() != "sqlite":
    raise SystemExit("This script is for local setup only.")

with Session(engine) as db:
    # Display existing employees
    employees = db.scalars(
        select(Employee).order_by(Employee.id)
    ).all()

    if not employees:
        raise SystemExit("No employees found.")

    print("\nExisting employees:")
    for employee in employees:
        print(f"{employee.id}: {employee.name} ({employee.role})")

    # Choose which employee this account belongs to
    employee_id = int(input("\nEmployee ID: "))

    employee = db.get(Employee, employee_id)

    if employee is None:
        raise SystemExit("Employee not found.")

    # Prevent linking two accounts to the same employee
    linked_account = db.scalar(
        select(User).where(User.employee_id == employee_id)
    )

    if linked_account:
        raise SystemExit("This employee already has an account.")

    username = input("Username: ").strip()
    password = getpass("Password: ")

    if not username or len(password) < 12:
        raise SystemExit(
            "Username is required and password must have at least 12 characters."
        )

    existing = db.scalar(
        select(User).where(User.username == username)
    )

    if existing:
        raise SystemExit("Username already exists.")

    # Create an employee account with restricted permissions
    new_user = User(
        username=username,
        password_hash=hash_password(password),
        permission_role="employee",
        employee_id=employee_id
    )

    db.add(new_user)
    db.commit()

    print(f"\nEmployee account created for {employee.name}!")
