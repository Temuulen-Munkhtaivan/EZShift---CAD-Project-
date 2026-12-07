from fastapi.testclient import TestClient
from main import app
from security import create_access_token
import main
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from database import Base, Employee, Shift, User

client = TestClient(app)



def manager_headers(test_engine, monkeypatch):
    # Configure the testing secret
    monkeypatch.setenv(
        "EZSHIFT_JWT_SECRET",
        "testing-only-secret-key-123456789012345"
    )

    with Session(test_engine) as db:
        # Check whether a test manager already exists
        manager = db.query(User).filter_by(
            username="test_manager"
        ).first()

        # Only create a manager if one doesn't exist
        if manager is None:
            manager = User(
                username="test_manager",
                password_hash="test-only-placeholder",
                permission_role="manager"
            )

            db.add(manager)
            db.commit()

        manager_id = manager.id

    # Generate a valid manager token
    token = create_access_token(manager_id)

    return {
        "Authorization": f"Bearer {token}"
    }


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "application": "EZShift"
    }

def test_home():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {
        "message": "EZShift API is running"
    }

def test_add_employee(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'post_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Use the test database
    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)

    # Create an employee using the API
    response = client.post(
        "/employees",
        json={"name": "Jamie", "role": "Chef"},
        headers=headers
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Jamie"

    # Check the employee was saved in SQLite
    with Session(test_engine) as session:
        saved_employee = session.get(
            Employee,
            response.json()["id"]
        )

        assert saved_employee is not None
        assert saved_employee.name == "Jamie"
        assert saved_employee.role == "Chef"

    test_engine.dispose()

def test_get_employees(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'get_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Add an employee to SQLite
    with Session(test_engine) as session:
        session.add(Employee(name="Taylor", role="Chef"))
        session.commit()

    # Use our temporary database
    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)
    
    response = client.get("/employees", headers=headers)

    assert response.status_code == 200
    assert response.json() == [
        {"id": 1, "name": "Taylor", "role": "Chef"}
    ]

    test_engine.dispose()
        
def test_update_employee(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'update_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Add an employee to the database
    with Session(test_engine) as session:
        employee = Employee(name="Jamie", role="Chef")
        session.add(employee)
        session.commit()
        session.refresh(employee)

        employee_id = employee.id

    # Use our test database
    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)
    
    # Update the employee through FastAPI
    response = client.put(
        f"/employees/{employee_id}",
        json={"name": "Jamie", "role": "Manager"},
        headers=headers
    )

    assert response.status_code == 200
    assert response.json()["role"] == "Manager"

    # Check that SQLite saved the changes
    with Session(test_engine) as session:
        updated_employee = session.get(Employee, employee_id)

        assert updated_employee is not None
        assert updated_employee.name == "Jamie"
        assert updated_employee.role == "Manager"

    test_engine.dispose()

def test_delete_employee(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'delete_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Add an employee to the database
    with Session(test_engine) as session:
        employee = Employee(name="Chris", role="Waiter")

        session.add(employee)
        session.commit()
        session.refresh(employee)

        employee_id = employee.id

    # Use the temporary database
    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)

    # Delete the employee using the API
    response = client.delete(f"/employees/{employee_id}", headers=headers)

    assert response.status_code == 200
    assert response.json()["message"] == "Employee deleted successfully"

    # Check the employee was removed from SQLite
    with Session(test_engine) as session:
        deleted_employee = session.get(Employee, employee_id)

        assert deleted_employee is None

    test_engine.dispose()
    
def test_delete_nonexistent_employee(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'missing_employee_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Use the temporary database
    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)

    # Try deleting an employee that doesn't exist
    response = client.delete("/employees/999999", headers=headers)

    assert response.status_code == 404

    test_engine.dispose()

def test_get_shifts(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'get_shifts_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create an employee and a shift
    with Session(test_engine) as session:
        employee = Employee(name="Morgan", role="Chef")
        session.add(employee)
        session.flush()

        employee_id = employee.id

        shift = Shift(
            employee_id=employee_id,
            date="2026-11-28",
            start_time="09:00",
            end_time="17:00"
        )

        session.add(shift)
        session.commit()

        shift_id = shift.id

    # Use our temporary database
    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)

    # Retrieve shifts using the API
    response = client.get("/shifts", headers=headers)

    assert response.status_code == 200

    assert response.json() == [
        {
            "id": shift_id,
            "employeeId": employee_id,
            "date": "2026-11-28",
            "startTime": "09:00",
            "endTime": "17:00"
        }
    ]

    test_engine.dispose()

def test_add_shift(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'post_shift_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create an employee
    with Session(test_engine) as session:
        employee = Employee(name="Morgan", role="Chef")

        session.add(employee)
        session.flush()

        employee_id = employee.id
        session.commit()

    # Use the temporary database
    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)

    # Create a shift using the API
    response = client.post(
        "/shifts",
        json={
            "employeeId": employee_id,
            "date": "2026-11-29",
            "startTime": "09:00",
            "endTime": "17:00"
        },
        headers=headers
    )

    assert response.status_code == 201
    assert response.json()["employeeId"] == employee_id

    # Check that the shift was saved in SQLite
    with Session(test_engine) as session:
        saved_shift = session.get(
            Shift,
            response.json()["id"]
        )

        assert saved_shift is not None
        assert saved_shift.date == "2026-11-29"
        assert saved_shift.start_time == "09:00"
        assert saved_shift.end_time == "17:00"
        
    # Try adding an overlapping shift
    conflict_response = client.post(
        "/shifts",
        json={
            "employeeId": employee_id,
            "date": "2026-11-29",
            "startTime": "12:00",
            "endTime": "15:00"
        },
        headers=headers
    )

    # The backend should reject this shift
    assert conflict_response.status_code == 409

def test_shift_nonexistent_employee(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'invalid_employee_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Use the temporary database
    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)

    # Try creating a shift for an employee who doesn't exist
    response = client.post(
        "/shifts",
        json={
            "employeeId": 9999,
            "date": "2026-12-08",
            "startTime": "09:00",
            "endTime": "17:00"
        },
        headers=headers
    )

    # The backend should reject this request
    assert response.status_code == 404
    assert response.json()["detail"] == "Employee not found"

    test_engine.dispose()


def test_back_to_back_shifts(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'back_to_back_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create an employee
    with Session(test_engine) as session:
        employee = Employee(name="Alex", role="Manager")
        session.add(employee)
        session.flush()

        employee_id = employee.id
        session.commit()

    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)

    # Create the first shift
    first_response = client.post(
        "/shifts",
        json={
            "employeeId": employee_id,
            "date": "2026-12-08",
            "startTime": "09:00",
            "endTime": "12:00"
        },
        headers=headers
    )

    assert first_response.status_code == 201

    # Second shift starts when the first ends
    second_response = client.post(
        "/shifts",
        json={
            "employeeId": employee_id,
            "date": "2026-12-08",
            "startTime": "12:00",
            "endTime": "15:00"
        },
        headers=headers
    )

    # Both shifts should be accepted
    assert second_response.status_code == 201
    
    # Confirm both shifts were saved
    response = client.get(
        "/shifts",
        headers=headers
    )

    assert response.status_code == 200
    assert len(response.json()) == 2


    test_engine.dispose()

def test_equal_shift_times(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'equal_shift_times.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create an employee
    with Session(test_engine) as session:
        employee = Employee(name="Alex", role="Manager")
        session.add(employee)
        session.flush()

        employee_id = employee.id
        session.commit()

    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)
    
    # Try creating a shift with identical times
    response = client.post(
        "/shifts",
        json={
            "employeeId": employee_id,
            "date": "2026-12-08",
            "startTime": "09:00",
            "endTime": "09:00"
        },
        headers=headers
    )

    # The backend should reject it
    assert response.status_code == 400
    assert response.json()["detail"] == (
        "End time must be after start time"
    )
    
    # Make sure no shift was saved
    shifts_response = client.get(
        "/shifts",
        headers=headers
    )

    assert shifts_response.status_code == 200
    assert shifts_response.json() == []


    test_engine.dispose()

def test_empty_employee_name(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'empty_name_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Use the temporary database
    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)

    # Try creating an employee with an empty name
    response = client.post(
        "/employees",
        json={
            "name": "   ",
            "role": "Barista"
        },
        headers=headers
    )

    # The backend should reject the employee
    assert response.status_code == 400
    
    # Verify the invalid employee was not saved
    employees_response = client.get(
        "/employees",
        headers=headers
    )

    assert employees_response.status_code == 200
    assert employees_response.json() == []

    test_engine.dispose()

def test_empty_employee_role(tmp_path, monkeypatch):

    # Create a temporary database
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'empty_role_test.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Use the temporary database
    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)

    # Try creating an employee with an empty role
    response = client.post(
        "/employees",
        json={
            "name": "Jamie",
            "role": "   "
        },
        headers=headers
    )

    # The backend should reject this request
    assert response.status_code == 400
    
    # Verify the employee was not saved
    employees_response = client.get(
        "/employees",
        headers=headers
    )


    assert employees_response.status_code == 200
    assert employees_response.json() == []

    test_engine.dispose()

@pytest.fixture
def shift_test_db(tmp_path, monkeypatch):
    test_engine = create_engine(
        f"sqlite:///{tmp_path / 'shift_rules.db'}",
        connect_args={"check_same_thread": False}
    )

    Base.metadata.create_all(test_engine)

    # Create two employees
    with Session(test_engine) as session:
        alex = Employee(name="Alex", role="Barista")
        sam = Employee(name="Sam", role="Waiter")

        session.add_all([alex, sam])
        session.flush()

        alex_id = alex.id
        sam_id = sam.id

        session.commit()

    monkeypatch.setattr(main, "engine", test_engine)
    headers = manager_headers(test_engine, monkeypatch)

    # Give Alex an existing shift
    response = client.post(
        "/shifts",
        json={
            "employeeId": alex_id,
            "date": "2026-12-03",
            "startTime": "09:00",
            "endTime": "17:00"
        },
        headers=headers
    )

    assert response.status_code == 201

    yield alex_id, sam_id


    test_engine.dispose()
    
def test_different_employees_same_time(shift_test_db, monkeypatch):
    alex_id, sam_id = shift_test_db

    # Authenticate as a manager
    headers = manager_headers(main.engine, monkeypatch)

    # Sam can work during Alex's existing shift
    response = client.post(
        "/shifts",
        json={
            "employeeId": sam_id,
            "date": "2026-12-03",
            "startTime": "12:00",
            "endTime": "15:00"
        },
        headers=headers
    )

    assert response.status_code == 201


def test_same_employee_different_date(shift_test_db, monkeypatch):
    alex_id, sam_id = shift_test_db

    # Reuse the manager account from our fixture
    headers = manager_headers(main.engine, monkeypatch)

    response = client.post(
        "/shifts",
        json={
            "employeeId": alex_id,
            "date": "2026-12-04",
            "startTime": "12:00",
            "endTime": "15:00"
        },
        headers=headers
    )

    assert response.status_code == 201

def test_invalid_shift_times(shift_test_db, monkeypatch):
    alex_id, sam_id = shift_test_db

    # Authenticate as a manager
    headers = manager_headers(main.engine, monkeypatch)

    response = client.post(
        "/shifts",
        json={
            "employeeId": alex_id,
            "date": "2026-12-03",
            "startTime": "18:00",
            "endTime": "11:00"
        },
        headers=headers
    )

    assert response.status_code == 400

