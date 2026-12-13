import os, sqlite3, secrets
from datetime import datetime, timedelta
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")
DB_PATH = os.path.join(os.path.dirname(__file__), "parking.db")

def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS slots(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slot_code TEXT UNIQUE NOT NULL,
            zone TEXT NOT NULL, vehicle_type TEXT NOT NULL DEFAULT 'Car',
            status TEXT NOT NULL DEFAULT 'Available'
        );
        CREATE TABLE IF NOT EXISTS bookings(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_ref TEXT UNIQUE NOT NULL,
            user_id INTEGER NOT NULL REFERENCES users(id),
            slot_id INTEGER NOT NULL REFERENCES slots(id),
            vehicle_number TEXT NOT NULL,
            vehicle_type TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT,
            status TEXT NOT NULL DEFAULT 'Booked',
            amount REAL NOT NULL DEFAULT 0
        );
        """)
        if not con.execute("SELECT id FROM users WHERE role='admin'").fetchone():
            con.execute("INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                ("System Admin","admin@smartpark.local",generate_password_hash("Admin@123"),"admin",datetime.now().isoformat(timespec="seconds")))
        if not con.execute("SELECT id FROM slots").fetchone():
            for zone, prefix, count in [("Ground Floor","G",12),("First Floor","F",12)]:
                for n in range(1,count+1):
                    con.execute("INSERT OR IGNORE INTO slots(slot_code,zone,vehicle_type,status) VALUES(?,?,?,?)",
                        (f"{prefix}-{n:02d}",zone,"Car","Available"))

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            abort(403)
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_user():
    return {"current_user": session.get("name"), "current_role": session.get("role")}

@app.route("/")
def index():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return render_template("landing.html")

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name","").strip()
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        if not name or not email or len(password) < 8:
            flash("Enter your name, a valid email and a password with at least 8 characters.","error")
        else:
            try:
                with db() as con:
                    con.execute("INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                        (name,email,generate_password_hash(password),"user",datetime.now().isoformat(timespec="seconds")))
                flash("Account created. Please sign in.","success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("This email is already registered.","error")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        with db() as con:
            user = con.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        if user and check_password_hash(user["password_hash"],password):
            session.clear()
            session.update(user_id=user["id"],name=user["name"],role=user["role"])
            return redirect(url_for("admin_dashboard" if user["role"]=="admin" else "dashboard"))
        flash("Incorrect email or password.","error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    with db() as con:
        slots = con.execute("SELECT * FROM slots ORDER BY zone,slot_code").fetchall()
        active = con.execute("""SELECT b.*,s.slot_code,s.zone FROM bookings b JOIN slots s ON s.id=b.slot_id
            WHERE b.user_id=? AND b.status IN ('Booked','Parked') ORDER BY b.id DESC""",(session["user_id"],)).fetchall()
        totals = con.execute("SELECT status,COUNT(*) c FROM slots GROUP BY status").fetchall()
    counts = {r["status"]:r["c"] for r in totals}
    return render_template("dashboard.html", slots=slots, active=active, counts=counts)

@app.route("/book/<int:slot_id>", methods=["POST"])
@login_required
def book(slot_id):
    vehicle = request.form.get("vehicle_number","").strip().upper()
    vehicle_type = request.form.get("vehicle_type","Car")
    if not vehicle or len(vehicle) < 4:
        flash("Enter a valid vehicle registration number.","error")
        return redirect(url_for("dashboard"))
    with db() as con:
        slot = con.execute("SELECT * FROM slots WHERE id=?",(slot_id,)).fetchone()
        if not slot or slot["status"] != "Available":
            flash("Sorry, this parking slot is no longer available.","error")
        else:
            ref = "SP-" + secrets.token_hex(3).upper()
            now = datetime.now().isoformat(timespec="seconds")
            con.execute("INSERT INTO bookings(booking_ref,user_id,slot_id,vehicle_number,vehicle_type,start_time) VALUES(?,?,?,?,?,?)",
                (ref,session["user_id"],slot_id,vehicle,vehicle_type,now))
            con.execute("UPDATE slots SET status='Reserved' WHERE id=?",(slot_id,))
            flash(f"Booking confirmed. Your reference is {ref}.","success")
    return redirect(url_for("dashboard"))

@app.route("/cancel/<int:booking_id>", methods=["POST"])
@login_required
def cancel(booking_id):
    with db() as con:
        booking = con.execute("SELECT * FROM bookings WHERE id=? AND user_id=?",(booking_id,session["user_id"])).fetchone()
        if booking and booking["status"] == "Booked":
            con.execute("UPDATE bookings SET status='Cancelled' WHERE id=?",(booking_id,))
            con.execute("UPDATE slots SET status='Available' WHERE id=?",(booking["slot_id"],))
            flash("Booking cancelled.","success")
    return redirect(url_for("dashboard"))

@app.route("/api/slots")
@login_required
def api_slots():
    with db() as con:
        rows = con.execute("SELECT id,slot_code,zone,vehicle_type,status FROM slots ORDER BY zone,slot_code").fetchall()
    return jsonify([dict(r) for r in rows])

@app.route("/admin")
@login_required
@admin_required
def admin_dashboard():
    with db() as con:
        stats = {
            "total": con.execute("SELECT COUNT(*) FROM slots").fetchone()[0],
            "available": con.execute("SELECT COUNT(*) FROM slots WHERE status='Available'").fetchone()[0],
            "occupied": con.execute("SELECT COUNT(*) FROM slots WHERE status='Occupied'").fetchone()[0],
            "reserved": con.execute("SELECT COUNT(*) FROM slots WHERE status='Reserved'").fetchone()[0],
            "revenue": con.execute("SELECT COALESCE(SUM(amount),0) FROM bookings").fetchone()[0],
            "users": con.execute("SELECT COUNT(*) FROM users WHERE role='user'").fetchone()[0]
        }
        bookings = con.execute("""SELECT b.*,u.name,s.slot_code FROM bookings b
            JOIN users u ON u.id=b.user_id JOIN slots s ON s.id=b.slot_id
            ORDER BY b.id DESC LIMIT 15""").fetchall()
        slots = con.execute("SELECT * FROM slots ORDER BY zone,slot_code").fetchall()
    return render_template("admin.html",stats=stats,bookings=bookings,slots=slots)

@app.route("/admin/slot/<int:slot_id>/status", methods=["POST"])
@login_required
@admin_required
def update_slot(slot_id):
    status = request.form.get("status")
    if status not in ("Available","Occupied","Reserved","Maintenance"):
        abort(400)
    with db() as con:
        con.execute("UPDATE slots SET status=? WHERE id=?",(status,slot_id))
    flash("Parking slot status updated.","success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/booking/<int:booking_id>/checkin", methods=["POST"])
@login_required
@admin_required
def checkin(booking_id):
    with db() as con:
        b = con.execute("SELECT * FROM bookings WHERE id=?",(booking_id,)).fetchone()
        if b and b["status"] == "Booked":
            con.execute("UPDATE bookings SET status='Parked' WHERE id=?",(booking_id,))
            con.execute("UPDATE slots SET status='Occupied' WHERE id=?",(b["slot_id"],))
            flash("Vehicle checked in.","success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/booking/<int:booking_id>/checkout", methods=["POST"])
@login_required
@admin_required
def checkout(booking_id):
    with db() as con:
        b = con.execute("SELECT * FROM bookings WHERE id=?",(booking_id,)).fetchone()
        if b and b["status"] == "Parked":
            start = datetime.fromisoformat(b["start_time"])
            hours = max(1, int((datetime.now()-start).total_seconds()/3600)+1)
            amount = hours * 30.0
            con.execute("UPDATE bookings SET status='Completed',end_time=?,amount=? WHERE id=?",
                (datetime.now().isoformat(timespec="seconds"),amount,booking_id))
            con.execute("UPDATE slots SET status='Available' WHERE id=?",(b["slot_id"],))
            flash(f"Checkout complete. Parking fee: ₹{amount:.2f} ({hours} hour(s)).","success")
    return redirect(url_for("admin_dashboard"))

@app.errorhandler(403)
def forbidden(e):
    return render_template("error.html",code=403,message="You do not have permission to view this page."),403

@app.errorhandler(404)
def not_found(e):
    return render_template("error.html",code=404,message="The page you requested could not be found."),404

init_db()
if __name__ == "__main__":
    app.run(debug=True)
