
from flask import Flask, render_template, request, redirect, url_for, flash, Response
import sqlite3
import re
import math
import csv
import io
import database

app = Flask(__name__)

# Secret key for Flask flash messages
app.secret_key = "employee_management_secret_key"


# Connect to SQLite database
def get_db_connection():
    connection = sqlite3.connect("employees.db")
    connection.row_factory = sqlite3.Row
    return connection


# Validate employee details
def validate_employee(employee_name, email, department, designation, salary):

    if not employee_name or not email or not department or not designation or not salary:
        return "All fields are required!"

    # Check email format
    email_pattern = r"^[\w.+-]+@[\w-]+\.[\w.-]+$"

    if not re.fullmatch(email_pattern, email):
        return "Please enter a valid email address!"

    # Check salary
    try:
        salary = float(salary)

        if not math.isfinite(salary) or salary <= 0 or salary > 100000000:
            return "Salary must be greater than 0 and within the allowed limit!"

    except ValueError:
        return "Please enter a valid salary!"

    return None


# Homepage - Display all employees and dashboard statistics
@app.route("/")
def home():

    connection = get_db_connection()

    employees = connection.execute(
        "SELECT * FROM employees"
    ).fetchall()

    total_employees = connection.execute(
        "SELECT COUNT(*) FROM employees"
    ).fetchone()[0]

    total_salary = connection.execute(
        "SELECT SUM(salary) FROM employees"
    ).fetchone()[0]

    if total_salary is None:
        total_salary = 0

    department_stats = connection.execute("""
        SELECT department, COUNT(*) AS total
        FROM employees
        GROUP BY department
        ORDER BY department
    """).fetchall()

    connection.close()

    return render_template(
        "index.html",
        employees=employees,
        total_employees=total_employees,
        department_stats=department_stats,
        total_salary=total_salary
    )


# Add Employee
@app.route("/add-employee", methods=["GET", "POST"])
def add_employee():

    if request.method == "POST":

        form_data = {
            "employee_id": request.form.get("employee_id", "").strip(),
            "employee_name": request.form.get("employee_name", "").strip(),
            "email": request.form.get("email", "").strip(),
            "department": request.form.get("department", "").strip(),
            "designation": request.form.get("designation", "").strip(),
            "salary": request.form.get("salary", "").strip()
        }

        employee_id = form_data["employee_id"]
        employee_name = form_data["employee_name"]
        email = form_data["email"]
        department = form_data["department"]
        designation = form_data["designation"]
        salary = form_data["salary"]

        try:
            employee_id = int(employee_id)

            if employee_id <= 0:
                return render_template(
                    "add_employee.html",
                    error="Employee ID must be a positive number!",
                    form_data=form_data
                )

        except ValueError:
            return render_template(
                "add_employee.html",
                error="Please enter a valid Employee ID!",
                form_data=form_data
            )

        error = validate_employee(
            employee_name, email, department, designation, salary
        )

        if error:
            return render_template(
                "add_employee.html",
                error=error,
                form_data=form_data
            )

        connection = get_db_connection()

        existing_employee = connection.execute(
            "SELECT * FROM employees WHERE employee_id = ?",
            (employee_id,)
        ).fetchone()

        if existing_employee:
            connection.close()

            return render_template(
                "add_employee.html",
                error="This Employee ID already exists!",
                form_data=form_data
            )

        connection.execute("""
            INSERT INTO employees
            (employee_id, employee_name, email, department, designation, salary)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            employee_id,
            employee_name,
            email,
            department,
            designation,
            float(salary)
        ))

        connection.commit()
        connection.close()

        flash(f"Employee {employee_name} registered successfully!", "success")

        return redirect(url_for("home"))

    return render_template("add_employee.html", form_data={})


# View Employee Profile
@app.route("/view-employee/<int:employee_id>")
def view_employee(employee_id):

    connection = get_db_connection()

    employee = connection.execute(
        "SELECT * FROM employees WHERE employee_id = ?",
        (employee_id,)
    ).fetchone()

    connection.close()

    if employee is None:
        return "Employee not found!", 404

    return render_template(
        "view_employee.html",
        employee=employee
    )


# Edit Employee
@app.route("/edit-employee/<int:employee_id>", methods=["GET", "POST"])
def edit_employee(employee_id):

    connection = get_db_connection()

    employee = connection.execute(
        "SELECT * FROM employees WHERE employee_id = ?",
        (employee_id,)
    ).fetchone()

    if employee is None:
        connection.close()
        return "Employee not found!"

    if request.method == "POST":

        # Collect updated form values
        form_data = {
            "employee_name": request.form.get("employee_name", "").strip(),
            "email": request.form.get("email", "").strip(),
            "department": request.form.get("department", "").strip(),
            "designation": request.form.get("designation", "").strip(),
            "salary": request.form.get("salary", "").strip()
        }

        employee_name = form_data["employee_name"]
        email = form_data["email"]
        department = form_data["department"]
        designation = form_data["designation"]
        salary = form_data["salary"]

        # Validate employee details
        error = validate_employee(
            employee_name, email, department, designation, salary
        )

        if error:
            connection.close()

            return render_template(
                "edit_employee.html",
                employee=employee,
                form_data=form_data,
                error=error
            )

        # Update employee in database
        connection.execute("""
            UPDATE employees
            SET employee_name = ?,
                email = ?,
                department = ?,
                designation = ?,
                salary = ?
            WHERE employee_id = ?
        """, (
            employee_name,
            email,
            department,
            designation,
            float(salary),
            employee_id
        ))

        connection.commit()
        connection.close()

        flash(f"Employee {employee_name} updated successfully!", "success")

        return redirect(url_for("home"))

    connection.close()

    return render_template(
        "edit_employee.html",
        employee=employee,
        form_data={}
    )


# Export Employees to CSV
@app.route("/export-employees")
def export_employees():

    connection = get_db_connection()

    employees = connection.execute("""
        SELECT employee_id, employee_name, email,
               department, designation, salary
        FROM employees
        ORDER BY employee_id
    """).fetchall()

    connection.close()

    # Create CSV file in memory
    output = io.StringIO(newline="")
    writer = csv.writer(output)

    # CSV column headings
    writer.writerow([
        "Employee ID",
        "Employee Name",
        "Email",
        "Department",
        "Designation",
        "Salary"
    ])

    # Add employee records
    for employee in employees:
        writer.writerow([
            employee["employee_id"],
            employee["employee_name"],
            employee["email"],
            employee["department"],
            employee["designation"],
            employee["salary"]
        ])

    # Prepare downloadable CSV response
    csv_content = output.getvalue().encode("utf-8-sig")

    response = Response(
        csv_content,
        mimetype="text/csv"
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=employees.csv"
    )

    return response


# Delete Employee
@app.route("/delete-employee/<int:employee_id>", methods=["POST"])
def delete_employee(employee_id):

    connection = get_db_connection()

    employee = connection.execute(
        "SELECT employee_name FROM employees WHERE employee_id = ?",
        (employee_id,)
    ).fetchone()

    if employee is None:
        connection.close()
        flash("Employee not found!", "error")
        return redirect(url_for("home"))

    employee_name = employee["employee_name"]

    connection.execute(
        "DELETE FROM employees WHERE employee_id = ?",
        (employee_id,)
    )

    connection.commit()
    connection.close()

    flash(f"Employee {employee_name} deleted successfully!", "success")

    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
