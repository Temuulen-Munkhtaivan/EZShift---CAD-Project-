from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from database import Base, Employee, Shift, User, BusinessSettings, engine
from datetime import date as Date, time as Time
from scheduling import shifts_overlap
from security import authenticate_user, create_access_token
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from security import get_user_id_from_token
from typing import Literal
from pydantic import BaseModel
from security import hash_password, verify_password
import time
from database import PasswordChange
from security import get_token_issue_time

app = FastAPI(title="EZShift API")
Base.metadata.create_all(bind=engine)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://ezshift-frontend.onrender.com"
    ],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"]
)

def get_db():
    with Session(engine) as session:
        yield session


# Read the Bearer token from requests
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    # Reject requests without a token
    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Check the token
    user_id = get_user_id_from_token(credentials.credentials)

    if user_id is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Find the account in the database
    user = db.get(User, user_id)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"}
        )
    # Reject tokens issued before the last password change
    password_change = db.get(PasswordChange, user.id)

    if password_change is not None:
        issued_ns = get_token_issue_time(
            credentials.credentials
        )

        if (
            issued_ns is None
            or issued_ns <= password_change.changed_at_ns
        ):
            raise HTTPException(
                status_code=401,
                detail="Session expired. Please sign in again.",
                headers={"WWW-Authenticate": "Bearer"}
            )

    return user

# Allow only managers to perform management actions
def require_manager(
    current_user: User = Depends(get_current_user)
):
    if current_user.permission_role != "manager":
        raise HTTPException(
            status_code=403,
            detail="Manager access required"
        )

    return current_user

class EmployeeCreate(BaseModel):
    name: str
    role: str

employees = [
    {"id": 1, "name": "Alex", "role": "Barista"},
    {"id": 2, "name": "Sam", "role": "Waiter"}
]

class ShiftCreate(BaseModel):
    employeeId: int
    date: Date
    startTime: Time
    endTime: Time

class LoginRequest(BaseModel):
    username: str
    password: str


@app.get("/")
def home():
    return {
        "message": "EZShift API is running"
    }

@app.get("/health")
def check_health():
    return {
        "status": "ok",
        "application": "EZShift"
    }

@app.post("/login")
def login(
    credentials: LoginRequest,
    db: Session = Depends(get_db)
):
    # Check username and password
    user = authenticate_user(
        db,
        credentials.username,
        credentials.password
    )

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Return an access token
    token = create_access_token(user.id)

    return {
        "access_token": token,
        "token_type": "bearer"
    }

@app.get("/me")
def get_my_account(
    current_user: User = Depends(get_current_user)
):
    return {
        "id": current_user.id,
        "username": current_user.username,
        "permission_role": current_user.permission_role,
        "employee_id": current_user.employee_id
    }


@app.get(
    "/employees",
    dependencies=[Depends(require_manager)]
)

def get_employees(db: Session = Depends(get_db)):

    employees_db = db.scalars(
        select(Employee).order_by(Employee.id)
    ).all()

    return [
        {
            "id": employee.id,
            "name": employee.name,
            "role": employee.role
        }
        for employee in employees_db
    ]
    
@app.get(
    "/shifts",
    dependencies=[Depends(require_manager)]
)
def get_shifts(db: Session = Depends(get_db)):

    shifts_db = db.scalars(
        select(Shift).order_by(Shift.id)
    ).all()

    return [
        {
            "id": shift.id,
            "employeeId": shift.employee_id,
            "date": shift.date,
            "startTime": shift.start_time,
            "endTime": shift.end_time
        }
        for shift in shifts_db
    ]

# Employees can view their own assigned shifts
@app.get("/my-shifts")
def get_my_shifts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Employee accounts must be linked to an employee
    if current_user.employee_id is None:
        raise HTTPException(
            status_code=403,
            detail="No employee record linked to this account"
        )

    # Only retrieve shifts belonging to this employee
    my_shifts = db.scalars(
        select(Shift).where(
            Shift.employee_id == current_user.employee_id
        ).order_by(Shift.id)
    ).all()

    return [
        {
            "id": shift.id,
            "employeeId": shift.employee_id,
            "date": shift.date,
            "startTime": shift.start_time,
            "endTime": shift.end_time
        }
        for shift in my_shifts
    ]


@app.post(
    "/shifts",
    status_code=201,
    dependencies=[Depends(require_manager)]
)

def add_shift(shift: ShiftCreate, db: Session = Depends(get_db)):

    # Check that the employee exists
    employee = db.get(Employee, shift.employeeId)

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    # Check that the shift times are valid
    if shift.endTime <= shift.startTime:
        raise HTTPException(
            status_code=400,
            detail="End time must be after start time"
        )
    
    # Convert the new shift details into strings
    shift_date = shift.date.isoformat()
    start_time = shift.startTime.strftime("%H:%M")
    end_time = shift.endTime.strftime("%H:%M")

    # Find this employee's shifts on the same date
    existing_shifts = db.scalars(
        select(Shift).where(
            Shift.employee_id == shift.employeeId,
            Shift.date == shift_date
        )
    ).all()

    # Check for overlapping shifts
    for existing in existing_shifts:
        if shifts_overlap(
            existing.start_time,
            existing.end_time,
            start_time,
            end_time
        ):
            raise HTTPException(
                status_code=409,
                detail="Employee already has a shift during this time"
            )

    # Create the new shift
    new_shift = Shift(
        employee_id=shift.employeeId,
        date=shift.date.isoformat(),
        start_time=shift.startTime.strftime("%H:%M"),
        end_time=shift.endTime.strftime("%H:%M")
    )

    # Save to SQLite
    db.add(new_shift)
    db.commit()
    db.refresh(new_shift)

    return {
        "id": new_shift.id,
        "employeeId": new_shift.employee_id,
        "date": new_shift.date,
        "startTime": new_shift.start_time,
        "endTime": new_shift.end_time
    }


@app.post(
    "/employees",
    status_code=201,
    dependencies=[Depends(require_manager)]
)

def add_employee(employee: EmployeeCreate, db: Session = Depends(get_db)):

    if not employee.name.strip() or not employee.role.strip():
        raise HTTPException(
            status_code=400,
            detail="Name and role are required"
        )

    new_employee = Employee(
        name=employee.name.strip(),
        role=employee.role.strip()
    )

    db.add(new_employee)
    db.commit()
    db.refresh(new_employee)

    return {
        "id": new_employee.id,
        "name": new_employee.name,
        "role": new_employee.role
    }
    

@app.put(
    "/employees/{employee_id}",
    dependencies=[Depends(require_manager)]
)

def update_employee(
    employee_id: int,
    updated_employee: EmployeeCreate,
    db: Session = Depends(get_db)
):

    # Validate the information
    if not updated_employee.name.strip() or not updated_employee.role.strip():
        raise HTTPException(
            status_code=400,
            detail="Name and role are required"
        )

    # Find the employee in SQLite
    employee = db.get(Employee, employee_id)

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    # Update employee details
    employee.name = updated_employee.name.strip()
    employee.role = updated_employee.role.strip()

    # Save changes
    db.commit()
    db.refresh(employee)

    return {
        "id": employee.id,
        "name": employee.name,
        "role": employee.role
    }


@app.delete(
    "/employees/{employee_id}",
    dependencies=[Depends(require_manager)]
)

def delete_employee(employee_id: int, db: Session = Depends(get_db)):

    employee = db.get(Employee, employee_id)

    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee not found"
        )

    db.delete(employee)
    db.commit()

    return {
        "message": "Employee deleted successfully"
    }

# Get the shared business theme
# Both managers and employees can read it
@app.get("/business-settings")
def get_business_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    settings = db.get(BusinessSettings, 1)

    if settings is None:
        return {"theme": "blue"}

    return {"theme": settings.theme}

# Request data for updating the business theme
class ThemeUpdate(BaseModel):
    theme: Literal["blue", "green", "purple", "orange"]


# Only Managers can change the business theme
@app.put(
    "/business-settings",
    dependencies=[Depends(require_manager)]
)
def update_business_settings(
    data: ThemeUpdate,
    db: Session = Depends(get_db)
):
    # Retrieve the shared business settings
    settings = db.get(BusinessSettings, 1)

    if settings is None:
        # Create settings if they don't exist
        settings = BusinessSettings(
            id=1,
            theme=data.theme
        )
        db.add(settings)
    else:
        # Update existing settings
        settings.theme = data.theme

    db.commit()

    return {"theme": settings.theme}


# Request data for changing a password
class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str


# Managers and Employees can change their own password
@app.post("/change-password")
def change_password(
    data: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Check the current password
    if not verify_password(
        data.current_password,
        current_user.password_hash
    ):
        raise HTTPException(
            status_code=400,
            detail="Current password is incorrect"
        )

    # Validate the new password
    if len(data.new_password) < 12:
        raise HTTPException(
            status_code=400,
            detail="New password must be at least 12 characters"
        )

    if data.current_password == data.new_password:
        raise HTTPException(
            status_code=400,
            detail="New password must be different"
        )

    # Save the new password hash
    current_user.password_hash = hash_password(
        data.new_password
    )

    # Record when the password changed
    password_change = db.get(
        PasswordChange,
        current_user.id
    )

    if password_change is None:
        password_change = PasswordChange(
            user_id=current_user.id,
            changed_at_ns=time.time_ns()
        )
        db.add(password_change)
    else:
        password_change.changed_at_ns = time.time_ns()

    # Save both changes together
    db.commit()


    return {"message": "Password changed successfully"}
