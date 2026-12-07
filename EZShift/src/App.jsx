import React, { useState, useEffect } from 'react';
import ChangePassword from "./ChangePassword.jsx";
const API_URL =
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

function App({ token, user, onLogout }) {
  // Business customisation
  const [businessName, setBusinessName] = useState(() => {
    return localStorage.getItem('ezshiftBusinessName') || 'My Business';
  });

  const [theme, setTheme] = useState('blue');
  useEffect(() => {
    async function loadTheme() {
      try {
        const response = await fetch(`${API_URL}/business-settings`, {
          headers: {
            Authorization: `Bearer ${token}`
          }
        });

        if (!response.ok) {
          throw new Error('Failed to load business theme');
        }

        const data = await response.json();
        setTheme(data.theme);
      } catch (error) {
        console.error('Error loading theme:', error);
      }
    }

    loadTheme();
  }, [token]);
  // Customisation window
  const [showCustomize, setShowCustomize] = useState(false);
  const [draftName, setDraftName] = useState(businessName);
  const [draftTheme, setDraftTheme] = useState(theme);

  function openCustomize() {
    setDraftName(businessName);
    setDraftTheme(theme);
    setShowCustomize(true);
  }

  async function saveCustomize(event) {
    event.preventDefault();

    const updatedName = draftName.trim();

    if (!updatedName) return;

    try {
      // Save the shared theme to the database
      const response = await fetch(`${API_URL}/business-settings`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          theme: draftTheme
        })
      });

      if (!response.ok) {
        throw new Error('Failed to save business theme');
      }

      const data = await response.json();

      // Update dashboard appearance
      setTheme(data.theme);
      setBusinessName(updatedName);

      // Keep business name saved locally for now
      localStorage.setItem('ezshiftBusinessName', updatedName);

      setShowCustomize(false);

    } catch (error) {
      console.error('Error saving customisation:', error);
      alert('Could not save the business theme.');
    }
  }


  // Employee information
  const [employees, setEmployees] = useState([]);


  useEffect(() => {
    fetch(`${API_URL}/employees`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    })
      .then((response) => {
        if (!response.ok) {
          throw new Error("Failed to load employees");
        }

        return response.json();
      })
      .then((data) => {
        setEmployees(Array.isArray(data) ? data : []);
      })
      .catch((error) => {
        console.error("Error loading employees:", error);
        setEmployees([]);
      });
  }, [token]);


  const [name, setName] = useState('');
  const [role, setRole] = useState('');

  // Shift information
  const [shifts, setShifts] = useState([]);
  const [employeeId, setEmployeeId] = useState('');
  const [shiftDate, setShiftDate] = useState('');
  const [startTime, setStartTime] = useState('');
  const [endTime, setEndTime] = useState('');
  const [message, setMessage] = useState('');


  useEffect(() => {
    fetch(`${API_URL}/shifts`, {
      headers: {
        Authorization: `Bearer ${token}`,
      },
    })
      .then((response) => {
        if (!response.ok) {
          throw new Error("Failed to load shifts");
        }

        return response.json();
      })
      .then((data) => {
        setShifts(Array.isArray(data) ? data : []);
      })
      .catch((error) => {
        console.error("Error loading shifts:", error);
        setShifts([]);
      });
  }, [token]);


  async function addEmployee(event) {
    event.preventDefault();

    if (!name.trim() || !role.trim()) return;

    try {
      const response = await fetch(`${API_URL}/employees`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          name: name.trim(),
          role: role.trim()
        })
      });

      if (!response.ok) {
        throw new Error('Failed to add employee');
      }

      const newEmployee = await response.json();

      setEmployees((currentEmployees) => [...currentEmployees, newEmployee]);

      setName('');
      setRole('');

    } catch (error) {
      console.error('Error adding employee:', error);
      alert('Could not add employee. Make sure the backend is running.');
    }
  }

  async function deleteEmployee(id) {
    const employee = employees.find((emp) => emp.id === id);

    if (!employee) return;

    const confirmed = window.confirm(
      `Are you sure you want to delete ${employee.name}?`
    );

    if (!confirmed) return;

    try {

      const response = await fetch(
        `${API_URL}/employees/${id}`,
        {
          method: 'DELETE',
          headers: {
            Authorization: `Bearer ${token}`
          }
        }
      );

      if (!response.ok) {
        throw new Error('Failed to delete employee');
      }

      setEmployees((currentEmployees) =>
        currentEmployees.filter((emp) => emp.id !== id)
      );

    } catch (error) {
      console.error('Error deleting employee:', error);
      alert('Could not delete employee. Make sure the backend is running.');
    }
  }

  async function editEmployee(id) {
    const employee = employees.find((emp) => emp.id === id);

    if (!employee) return;

    const newName = prompt('Enter new name:', employee.name);
    if (newName === null || !newName.trim()) return;

    const newRole = prompt('Enter new role:', employee.role);
    if (newRole === null || !newRole.trim()) return;

    try {
      const response = await fetch(
        `${API_URL}/employees/${id}`,
        {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${token}`
          },
          body: JSON.stringify({
            name: newName.trim(),
            role: newRole.trim()
          })
        }
      );

      if (!response.ok) {
        throw new Error('Failed to update employee');
      }

      const updatedEmployee = await response.json();

      setEmployees((currentEmployees) =>
        currentEmployees.map((emp) =>
          emp.id === id ? updatedEmployee : emp
        )
      );

    } catch (error) {
      console.error('Error updating employee:', error);
      alert('Could not update employee. Make sure the backend is running.');
    }
  }

  async function addShift(event) {
    event.preventDefault();

    if (!employeeId || !shiftDate || !startTime || !endTime) {
      return;
    }

    if (endTime <= startTime) {
      setMessage('End time must be after start time.');
      return;
    }

    // Check for overlapping shifts
    const conflict = shifts.some((shift) => {
      return (
        shift.employeeId === Number(employeeId) &&
        shift.date === shiftDate &&
        startTime < shift.endTime &&
        endTime > shift.startTime
      );
    });

    if (conflict) {
      setMessage('Shift conflict! Employee already has a shift during this time.');
      return;
    }

    try {
      // Send the new shift to FastAPI
      const response = await fetch(`${API_URL}/shifts`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`
        },
        body: JSON.stringify({
          employeeId: Number(employeeId),
          date: shiftDate,
          startTime: startTime,
          endTime: endTime
        })
      });

      if (!response.ok) {
        throw new Error('Failed to add shift');
      }

      // Get the saved shift from SQLite
      const newShift = await response.json();

      setShifts((currentShifts) => [...currentShifts, newShift]);

      // Clear the form
      setEmployeeId('');
      setShiftDate('');
      setStartTime('');
      setEndTime('');

      setMessage('Shift added successfully!');

    } catch (error) {
      console.error('Error adding shift:', error);
      setMessage('Could not add shift. Make sure the backend is running.');
    }
  }

  return (
    <main className={`container theme-${theme}`}>

      <header>
        <div className="business-header">
          <div>
            <h1>{businessName}</h1>
            <p>Staff & Shift Management</p>
            <small className="powered-by">Powered by EZShift</small>
          </div>
          <div className="header-actions">
            <button
              type="button"
              className="business-edit-button"
              onClick={openCustomize}
            >
              ⚙ Customize
            </button>

            <ChangePassword token={token} onPasswordChanged={onLogout} />

            <button
              type="button"
              className="business-edit-button"
              onClick={onLogout}
            >
              Sign Out
            </button>
          </div>
        </div>
      </header>

      {showCustomize && (
        <div
          className="customize-overlay"
          onClick={() => setShowCustomize(false)}
        >
          <div
            className="customize-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="customize-title"
            onClick={(event) => event.stopPropagation()}
          >
            <h2 id="customize-title">Customize Your Business</h2>

            <p>Personalize your EZShift dashboard.</p>

            <form onSubmit={saveCustomize}>
              <label htmlFor="business-name">Business Name</label>

              <input
                id="business-name"
                type="text"
                value={draftName}
                onChange={(event) => setDraftName(event.target.value)}
                maxLength={60}
                required
              />

              <label htmlFor="business-theme">Dashboard Theme</label>

              <select
                id="business-theme"
                value={draftTheme}
                onChange={(event) => setDraftTheme(event.target.value)}
              >
                <option value="blue">Ocean Blue</option>
                <option value="green">Forest Green</option>
                <option value="purple">Royal Purple</option>
                <option value="orange">Warm Orange</option>
              </select>

              <div className="customize-actions">
                <button
                  type="button"
                  className="cancel-button"
                  onClick={() => setShowCustomize(false)}
                >
                  Cancel
                </button>

                <button type="submit">
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <section className="panel add-employee-panel">
        <h2>Add an employee</h2>

        <form onSubmit={addEmployee}>
          <input
            placeholder="Employee name"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />

          <input
            placeholder="Role (e.g. Barista)"
            value={role}
            onChange={(event) => setRole(event.target.value)}
          />

          <button type="submit">Add employee</button>
        </form>
      </section>

      <section className="panel employee-list-panel">
        <h2>Employees ({employees.length})</h2>

        <ul>
          {employees.map((employee) => (
            <li key={employee.id}>
              <span>{employee.name}</span>
              <small>{employee.role}</small>

              <div className="actions">
                <button onClick={() => editEmployee(employee.id)}>
                  Edit
                </button>

                <button onClick={() => deleteEmployee(employee.id)}>
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      </section>

      <section className="panel add-shift-panel">
        <h2>Add a Shift</h2>

        <form onSubmit={addShift}>
          <select
            value={employeeId}
            onChange={(e) => setEmployeeId(e.target.value)}
            required
          >
            <option value="">Select Employee</option>

            {employees.map((employee) => (
              <option key={employee.id} value={employee.id}>
                {employee.name}
              </option>
            ))}
          </select>

          <input
            type="date"
            value={shiftDate}
            onChange={(e) => setShiftDate(e.target.value)}
            required
          />

          <input
            type="time"
            value={startTime}
            onChange={(e) => setStartTime(e.target.value)}
            required
          />

          <input
            type="time"
            value={endTime}
            onChange={(e) => setEndTime(e.target.value)}
            required
          />

          <button type="submit">Add Shift</button>
        </form>

        <p>{message}</p>
        <p>Total shifts: {shifts.length}</p>
      </section>


      <section className="panel assigned-shifts-panel">
        <h2>Assigned Shifts ({shifts.length})</h2>

        {shifts.length === 0 ? (
          <p>No shifts added yet.</p>
        ) : (
          <ul>
            {shifts.map((shift) => {
              const employee = employees.find(
                (emp) => emp.id === shift.employeeId
              );

              return (
                <li key={shift.id}>
                  <span>
                    {employee ? employee.name : 'Deleted employee'}
                  </span>

                  <small>
                    {shift.date} | {shift.startTime} - {shift.endTime}
                  </small>
                </li>
              );
            })}
          </ul>
        )}
      </section>

    </main>
  );
}

export default App;
