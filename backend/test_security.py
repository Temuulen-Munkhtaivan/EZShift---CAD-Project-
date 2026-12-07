from security import hash_password, verify_password
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from database import Base, User
from security import authenticate_user
from security import create_access_token, get_user_id_from_token
from fastapi.testclient import TestClient
import main
import pytest
from fastapi import HTTPException
from main import require_manager
from database import User
from database import Base, User, Employee, Shift, BusinessSettings
from security import create_access_token
from security import hash_password, verify_password, create_access_token

def test_password_hashing():

    password = "DemoPassword123!"

    # Hash the password
    hashed = hash_password(password)

    # Password must not be stored as plain text
    assert hashed != password

    # Check that Argon2 was used
    assert hashed.startswith("$argon2id$")

    # Correct password should work
    assert verify_password(password, hashed) is True

    # Incorrect password should fail
    assert verify_password("WrongPassword", hashed) is False
def test_user_authentication(tmp_path):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'auth_test.db'}"
    )

    Base.metadata.create_all(test_engine)

    with Session(test_engine) as db:

        # Create a test manager with a hashed password
        manager = User(
            username="testmanager",
            password_hash=hash_password("SecurePass123!"),
            permission_role="manager"
        )

        db.add(manager)
        db.commit()

        # Correct login details
        valid_user = authenticate_user(
            db, "testmanager", "SecurePass123!"
        )

        assert valid_user is not None
        assert valid_user.permission_role == "manager"

        # Incorrect password
        assert authenticate_user(
            db, "testmanager", "WrongPassword"
        ) is None

        # Username does not exist
        assert authenticate_user(
            db, "unknownuser", "SecurePass123!"
        ) is None

    test_engine.dispose()

def test_access_token(monkeypatch):

    # Test-only secret, not a production credential
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    # Generate a token for user ID 1
    token = create_access_token(1)

    assert isinstance(token, str)

    # A valid token should identify its user
    assert get_user_id_from_token(token) == 1

    # An invalid token must be rejected
    assert get_user_id_from_token("invalid-token") is None

def test_login_endpoint(tmp_path, monkeypatch):

    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'login_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create a test manager
    with Session(test_engine) as db:
        manager = User(
            username="manager1",
            password_hash=hash_password("SecurePass123!"),
            permission_role="manager"
        )

        db.add(manager)
        db.commit()
        manager_id = manager.id

    # Use the test database and secret
    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    with TestClient(main.app) as client:

        # Correct login
        response = client.post(
            "/login",
            json={
                "username": "manager1",
                "password": "SecurePass123!"
            }
        )

        assert response.status_code == 200
        assert response.json()["token_type"] == "bearer"

        token = response.json()["access_token"]
        assert get_user_id_from_token(token) == manager_id

        # Incorrect password
        response = client.post(
            "/login",
            json={
                "username": "manager1",
                "password": "WrongPassword"
            }
        )

        assert response.status_code == 401

        # Unknown username
        response = client.post(
            "/login",
            json={
                "username": "unknown",
                "password": "SecurePass123!"
            }
        )

        assert response.status_code == 401

    test_engine.dispose()

def test_me_requires_valid_token(tmp_path, monkeypatch):

    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'me_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create a test manager
    with Session(test_engine) as db:
        manager = User(
            username="manager1",
            password_hash=hash_password("SecurePass123!"),
            permission_role="manager"
        )

        db.add(manager)
        db.commit()

    monkeypatch.setattr(main, "engine", test_engine)

    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    with TestClient(main.app) as client:

        # No token should be rejected
        response = client.get("/me")
        assert response.status_code == 401

        # Invalid token should be rejected
        response = client.get(
            "/me",
            headers={"Authorization": "Bearer invalid-token"}
        )
        assert response.status_code == 401

        # Log in with the correct details
        login_response = client.post(
            "/login",
            json={
                "username": "manager1",
                "password": "SecurePass123!"
            }
        )

        assert login_response.status_code == 200
        token = login_response.json()["access_token"]

        # Access the protected endpoint
        response = client.get(
            "/me",
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 200
        assert response.json()["username"] == "manager1"
        assert response.json()["permission_role"] == "manager"

        # Sensitive information must not be returned
        assert "password_hash" not in response.json()

    test_engine.dispose()

def test_manager_permissions():

    # Create test users (no database required)
    manager = User(
        username="testmanager",
        password_hash="test-placeholder",
        permission_role="manager"
    )

    employee = User(
        username="testemployee",
        password_hash="test-placeholder",
        permission_role="employee"
    )

    # Managers should be allowed
    result = require_manager(manager)

    assert result is manager

    # Employees should be rejected
    with pytest.raises(HTTPException) as error:
        require_manager(employee)

    assert error.value.status_code == 403
    assert error.value.detail == "Manager access required"

def test_employee_can_only_view_own_shifts(tmp_path, monkeypatch):

    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'my_shifts_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    with Session(test_engine) as db:
        # Create two employees
        alex = Employee(name="Alex", role="Barista")
        jamie = Employee(name="Jamie", role="Waiter")

        db.add_all([alex, jamie])
        db.flush()

        alex_id = alex.id
        jamie_id = jamie.id

        # Create a shift for each employee
        db.add_all([
            Shift(
                employee_id=alex_id,
                date="2026-12-08",
                start_time="09:00",
                end_time="17:00"
            ),
            Shift(
                employee_id=jamie_id,
                date="2026-12-08",
                start_time="10:00",
                end_time="18:00"
            )
        ])

        # Link Alex's user account to Alex's employee record
        user = User(
            username="alex",
            password_hash=hash_password("SecurePass123!"),
            permission_role="employee",
            employee_id=alex_id
        )

        db.add(user)
        db.commit()
        user_id = user.id

    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    with TestClient(main.app) as client:
        # Requests without a token must fail
        response = client.get("/my-shifts")
        assert response.status_code == 401

        # Log in as Alex
        token = create_access_token(user_id)

        response = client.get(
            "/my-shifts",
            headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 200

        shifts = response.json()

        # Alex should only see his own shift
        assert len(shifts) == 1
        assert shifts[0]["employeeId"] == alex_id
        assert shifts[0]["employeeId"] != jamie_id

    test_engine.dispose()

def test_employee_creation_requires_manager(tmp_path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'manager_access_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create two accounts in the test database
    with Session(test_engine) as db:
        manager = User(
            username="manager_test",
            password_hash=hash_password("TestPassword123!"),
            permission_role="manager"
        )

        employee = User(
            username="employee_test",
            password_hash=hash_password("TestPassword123!"),
            permission_role="employee"
        )

        db.add_all([manager, employee])
        db.commit()

        manager_id = manager.id
        employee_id = employee.id

    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    employee_data = {
        "name": "Alex",
        "role": "Barista"
    }

    with TestClient(main.app) as client:
        # No login token
        response = client.post(
            "/employees",
            json=employee_data
        )
        assert response.status_code == 401

        # Employee account
        employee_token = create_access_token(employee_id)

        response = client.post(
            "/employees",
            json=employee_data,
            headers={
                "Authorization": f"Bearer {employee_token}"
            }
        )
        assert response.status_code == 403

        # Manager account
        manager_token = create_access_token(manager_id)

        response = client.post(
            "/employees",
            json=employee_data,
            headers={
                "Authorization": f"Bearer {manager_token}"
            }
        )
        assert response.status_code == 201
        assert response.json()["name"] == "Alex"

    test_engine.dispose()

def test_employee_edit_requires_manager(tmp_path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'edit_permission_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create an employee and two user accounts
    with Session(test_engine) as db:
        alex = Employee(name="Alex", role="Barista")

        manager = User(
            username="manager_test",
            password_hash="test-placeholder",
            permission_role="manager"
        )

        employee = User(
            username="employee_test",
            password_hash="test-placeholder",
            permission_role="employee"
        )

        db.add_all([alex, manager, employee])
        db.commit()

        alex_id = alex.id
        manager_id = manager.id
        employee_user_id = employee.id

    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    updated_data = {
        "name": "Alex",
        "role": "Senior Barista"
    }

    with TestClient(main.app) as client:
        url = f"/employees/{alex_id}"

        # No token
        response = client.put(url, json=updated_data)
        assert response.status_code == 401

        # Employee token
        employee_token = create_access_token(employee_user_id)

        response = client.put(
            url,
            json=updated_data,
            headers={
                "Authorization": f"Bearer {employee_token}"
            }
        )
        assert response.status_code == 403

        # Manager token
        manager_token = create_access_token(manager_id)

        response = client.put(
            url,
            json=updated_data,
            headers={
                "Authorization": f"Bearer {manager_token}"
            }
        )

        assert response.status_code == 200
        assert response.json()["role"] == "Senior Barista"

    test_engine.dispose()

def test_employee_delete_requires_manager(tmp_path, monkeypatch):

    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'delete_permission_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create an employee and two user accounts
    with Session(test_engine) as db:
        alex = Employee(name="Alex", role="Barista")

        manager = User(
            username="manager_test",
            password_hash="test-placeholder",
            permission_role="manager"
        )

        employee = User(
            username="employee_test",
            password_hash="test-placeholder",
            permission_role="employee"
        )

        db.add_all([alex, manager, employee])
        db.commit()

        alex_id = alex.id
        manager_id = manager.id
        employee_user_id = employee.id

    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    url = f"/employees/{alex_id}"

    with TestClient(main.app) as client:

        # No token should be rejected
        response = client.delete(url)
        assert response.status_code == 401

        # Employee must not be allowed to delete
        employee_token = create_access_token(employee_user_id)

        response = client.delete(
            url,
            headers={
                "Authorization": f"Bearer {employee_token}"
            }
        )

        assert response.status_code == 403

        # Manager should be allowed
        manager_token = create_access_token(manager_id)

        response = client.delete(
            url,
            headers={
                "Authorization": f"Bearer {manager_token}"
            }
        )

        assert response.status_code == 200
        assert response.json()["message"] == (
            "Employee deleted successfully"
        )

    test_engine.dispose()

def test_shift_creation_requires_manager(tmp_path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'shift_permission_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create an employee record and two user accounts
    with Session(test_engine) as db:
        alex = Employee(name="Alex", role="Barista")

        manager = User(
            username="manager_test",
            password_hash="test-placeholder",
            permission_role="manager"
        )

        employee = User(
            username="employee_test",
            password_hash="test-placeholder",
            permission_role="employee"
        )

        db.add_all([alex, manager, employee])
        db.commit()

        alex_id = alex.id
        manager_id = manager.id
        employee_user_id = employee.id

    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    shift_data = {
        "employeeId": alex_id,
        "date": "2026-12-09",
        "startTime": "09:00",
        "endTime": "17:00"
    }

    with TestClient(main.app) as client:
        # No token
        response = client.post(
            "/shifts",
            json=shift_data
        )
        assert response.status_code == 401

        # Employee token
        employee_token = create_access_token(employee_user_id)

        response = client.post(
            "/shifts",
            json=shift_data,
            headers={
                "Authorization": f"Bearer {employee_token}"
            }
        )
        assert response.status_code == 403

        # Manager token
        manager_token = create_access_token(manager_id)

        response = client.post(
            "/shifts",
            json=shift_data,
            headers={
                "Authorization": f"Bearer {manager_token}"
            }
        )

        assert 200 <= response.status_code < 300

    # Only the manager's request should create a shift
    with Session(test_engine) as db:
        assert db.query(Shift).count() == 1

    test_engine.dispose()

def test_employee_list_requires_manager(tmp_path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'employee_list_permission.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create an employee and two accounts
    with Session(test_engine) as db:
        alex = Employee(name="Alex", role="Barista")

        manager = User(
            username="manager_test",
            password_hash="test-placeholder",
            permission_role="manager"
        )

        employee = User(
            username="employee_test",
            password_hash="test-placeholder",
            permission_role="employee"
        )

        db.add_all([alex, manager, employee])
        db.commit()

        manager_id = manager.id
        employee_user_id = employee.id

    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    with TestClient(main.app) as client:

        # No token
        response = client.get("/employees")
        assert response.status_code == 401

        # Employee token
        employee_token = create_access_token(employee_user_id)

        response = client.get(
            "/employees",
            headers={
                "Authorization": f"Bearer {employee_token}"
            }
        )
        assert response.status_code == 403

        # Manager token
        manager_token = create_access_token(manager_id)

        response = client.get(
            "/employees",
            headers={
                "Authorization": f"Bearer {manager_token}"
            }
        )

        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["name"] == "Alex"

    test_engine.dispose()

def test_shift_list_requires_manager(tmp_path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'shift_list_permission.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    with Session(test_engine) as db:
        alex = Employee(name="Alex", role="Barista")

        manager = User(
            username="manager_test",
            password_hash="test-placeholder",
            permission_role="manager"
        )

        employee = User(
            username="employee_test",
            password_hash="test-placeholder",
            permission_role="employee"
        )

        db.add_all([alex, manager, employee])
        db.commit()

        manager_id = manager.id
        employee_user_id = employee.id

    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    with TestClient(main.app) as client:
        # No token
        response = client.get("/shifts")
        assert response.status_code == 401

        # Employee token
        employee_token = create_access_token(employee_user_id)

        response = client.get(
            "/shifts",
            headers={
                "Authorization": f"Bearer {employee_token}"
            }
        )
        assert response.status_code == 403

        # Manager token
        manager_token = create_access_token(manager_id)

        response = client.get(
            "/shifts",
            headers={
                "Authorization": f"Bearer {manager_token}"
            }
        )

        assert response.status_code == 200
        assert response.json() == []

    test_engine.dispose()

def test_business_theme_permissions(tmp_path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'business_theme_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create Manager and Employee accounts
    with Session(test_engine) as db:
        manager = User(
            username="theme_manager",
            password_hash="test-placeholder",
            permission_role="manager"
        )

        employee = User(
            username="theme_employee",
            password_hash="test-placeholder",
            permission_role="employee"
        )

        db.add_all([manager, employee])
        db.commit()

        manager_id = manager.id
        employee_id = employee.id

    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    manager_token = create_access_token(manager_id)
    employee_token = create_access_token(employee_id)

    manager_headers = {
        "Authorization": f"Bearer {manager_token}"
    }

    employee_headers = {
        "Authorization": f"Bearer {employee_token}"
    }

    with TestClient(main.app) as client:

        # No login should be rejected
        response = client.get("/business-settings")
        assert response.status_code == 401

        # Employee can read the default theme
        response = client.get(
            "/business-settings",
            headers=employee_headers
        )
        assert response.status_code == 200
        assert response.json()["theme"] == "blue"

        # Employee cannot change the theme
        response = client.put(
            "/business-settings",
            json={"theme": "orange"},
            headers=employee_headers
        )
        assert response.status_code == 403

        # Manager can change the theme
        response = client.put(
            "/business-settings",
            json={"theme": "orange"},
            headers=manager_headers
        )
        assert response.status_code == 200
        assert response.json()["theme"] == "orange"

        # Employee should now see the Manager's theme
        response = client.get(
            "/business-settings",
            headers=employee_headers
        )
        assert response.status_code == 200
        assert response.json()["theme"] == "orange"

    # Confirm the setting is saved in SQLite
    with Session(test_engine) as db:
        settings = db.get(BusinessSettings, 1)
        assert settings is not None
        assert settings.theme == "orange"

    test_engine.dispose()

def test_change_password(tmp_path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'password_change_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    old_password = "OldPassword123!"
    new_password = "NewPassword456!"

    # Create an employee account
    with Session(test_engine) as db:
        user = User(
            username="password_test",
            password_hash=hash_password(old_password),
            permission_role="employee"
        )

        db.add(user)
        db.commit()
        user_id = user.id

    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    token = create_access_token(user_id)
    headers = {
        "Authorization": f"Bearer {token}"
    }

    with TestClient(main.app) as client:

        # 1. No login token
        response = client.post(
            "/change-password",
            json={
                "current_password": old_password,
                "new_password": new_password
            }
        )
        assert response.status_code == 401

        # 2. Incorrect current password
        response = client.post(
            "/change-password",
            json={
                "current_password": "WrongPassword123!",
                "new_password": new_password
            },
            headers=headers
        )
        assert response.status_code == 400

        # 3. New password is too short
        response = client.post(
            "/change-password",
            json={
                "current_password": old_password,
                "new_password": "short"
            },
            headers=headers
        )
        assert response.status_code == 400

        # 4. New password is the same as the old one
        response = client.post(
            "/change-password",
            json={
                "current_password": old_password,
                "new_password": old_password
            },
            headers=headers
        )
        assert response.status_code == 400

        # 5. Valid password change
        response = client.post(
            "/change-password",
            json={
                "current_password": old_password,
                "new_password": new_password
            },
            headers=headers
        )

        assert response.status_code == 200
        assert response.json()["message"] == (
            "Password changed successfully"
        )

    # Confirm the database contains the new password hash
    with Session(test_engine) as db:
        updated_user = db.get(User, user_id)

        assert verify_password(
            new_password,
            updated_user.password_hash
        )

        assert not verify_password(
            old_password,
            updated_user.password_hash
        )

        assert updated_user.password_hash != new_password

    test_engine.dispose()

def test_old_token_rejected_after_password_change(tmp_path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'token_invalidation_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create a test account
    with Session(test_engine) as db:
        user = User(
            username="token_test",
            password_hash=hash_password("OldPassword123!"),
            permission_role="employee"
        )

        db.add(user)
        db.commit()
        user_id = user.id

    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    token = create_access_token(user_id)
    headers = {"Authorization": f"Bearer {token}"}

    with TestClient(main.app) as client:
        # Token should work before password change
        response = client.get("/me", headers=headers)
        assert response.status_code == 200

        # Change the password
        response = client.post(
            "/change-password",
            json={
                "current_password": "OldPassword123!",
                "new_password": "NewPassword456!"
            },
            headers=headers
        )
        assert response.status_code == 200

        # Old token should no longer work
        response = client.get("/me", headers=headers)
        assert response.status_code == 401
        
        
        # Old password should no longer work
        response = client.post(
            "/login",
            json={
                "username": "token_test",
                "password": "OldPassword123!"
            }
        )
        assert response.status_code == 401

        # User can sign in with the new password
        response = client.post(
            "/login",
            json={
                "username": "token_test",
                "password": "NewPassword456!"
            }
        )
        assert response.status_code == 200

        # The newly issued JWT should work
        new_token = response.json()["access_token"]

        response = client.get(
            "/me",
            headers={
                "Authorization": f"Bearer {new_token}"
            }
        )

        assert response.status_code == 200
        assert response.json()["username"] == "token_test"


    test_engine.dispose()
