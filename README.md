# SmartPark – Smart Parking Management System

A professional full-stack mini project built with Python Flask, SQLite, HTML, CSS and JavaScript.

## Features
- User registration and secure password hashing
- Role-based Admin and User login
- Live parking slot dashboard (polls the API every 5 seconds)
- Slot reservation and booking reference generation
- Vehicle registration capture
- Admin slot status management
- Vehicle check-in and check-out
- Hourly parking fee calculation (₹30/hour, rounded up, minimum one hour)
- Admin metrics, revenue summary and booking history
- Responsive layout

## Requirements
- Windows 10/11
- Python 3.10 or later
- VS Code (recommended)

## Run on Windows PowerShell
1. Extract `SmartParkingSystem.zip`.
2. Open the extracted `smart_parking_system` folder in VS Code.
3. Open Terminal → New Terminal.
4. Run these commands one by one:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
py app.py
```

5. Open `http://127.0.0.1:5000` in your browser.

If PowerShell blocks activation, run:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

## Demo Admin Login
- Email: `admin@smartpark.local`
- Password: `Admin@123`

Create a normal user through the Register page.

## Demo workflow
1. Register a user and log in.
2. Select an Available slot and enter a vehicle registration number.
3. The slot changes to Reserved and appears in My Active Bookings.
4. Sign out and sign in as Admin.
5. In Admin Dashboard, use Check In to mark the vehicle Parked.
6. Use Check Out to complete the booking and calculate the fee.
7. The slot becomes Available again.

## Parking fee
Demo rate: ₹30 per hour. Billing rounds up to the next hour and charges at least one hour. Change `hours * 30.0` in `app.py` if your project brief specifies another rate.

## Important project notes
- This version simulates sensor-driven slot availability in software. It does not connect to physical ultrasonic/IR sensors or a microcontroller.
- For real deployment, set a strong `SECRET_KEY`, disable Flask debug mode, use HTTPS, add CSRF protection, database backups and production hosting.
- The local SQLite database `parking.db` is created automatically on first run.
- Demo admin credentials are for local demonstration only. Change them before deployment.

## Suggested future enhancements
- QR code ticket generation and scanning
- IoT sensor integration using ESP32 + ultrasonic sensor
- Online payment gateway integration
- Email/SMS booking notifications
- Multi-location parking support
