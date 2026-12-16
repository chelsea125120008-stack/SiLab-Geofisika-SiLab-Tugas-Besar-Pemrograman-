import hashlib
import json
import secrets
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path


class Database:
    """Akses SQLite, migrasi bertahap, dan pencadangan database lama."""

    def __init__(self, db_path="data/silab.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.backup_path = None
        self._backup_existing_database()
        self.initialize()

    def _backup_existing_database(self):
        if not self.db_path.exists() or not self.db_path.stat().st_size:
            return
        # Cadangkan hanya ketika mendeteksi skema lama, bukan pada setiap rerun Streamlit.
        try:
            with sqlite3.connect(self.db_path) as conn:
                tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                booking_cols = {r[1] for r in conn.execute("PRAGMA table_info(bookings)")} if "bookings" in tables else set()
                equipment_cols = {r[1] for r in conn.execute("PRAGMA table_info(equipment)")} if "equipment" in tables else set()
                needs_backup = ("users" not in tables or "advisor_name" not in booking_cols or "status" not in equipment_cols)
        except sqlite3.DatabaseError:
            needs_backup = True
        if needs_backup:
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            target = self.db_path.with_name(f"{self.db_path.stem}_backup_{stamp}{self.db_path.suffix}")
            shutil.copy2(self.db_path, target)
            self.backup_path = target

    def connect(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    @staticmethod
    def _hash_password(password, salt=None):
        salt = salt or secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 180000).hex()
        return f"{salt}${digest}"

    @staticmethod
    def _verify_password(password, stored):
        try:
            salt, expected = stored.split("$", 1)
            actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 180000).hex()
            return secrets.compare_digest(actual, expected)
        except (ValueError, AttributeError):
            return False

    def initialize(self):
        with self.connect() as conn:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                borrower TEXT NOT NULL, lab TEXT NOT NULL, date TEXT NOT NULL,
                start_time TEXT NOT NULL, end_time TEXT NOT NULL, equipment TEXT,
                quantity INTEGER NOT NULL DEFAULT 0, purpose TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Menunggu', approval_note TEXT DEFAULT '',
                returned INTEGER NOT NULL DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS returns (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                booking_id INTEGER NOT NULL UNIQUE, checklist TEXT NOT NULL,
                condition TEXT NOT NULL, note TEXT, returned_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (booking_id) REFERENCES bookings(id)
            );
            CREATE TABLE IF NOT EXISTS equipment (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
                total_units INTEGER NOT NULL, lab TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL, password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin','laboran','dosen','mahasiswa')),
                active INTEGER NOT NULL DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS handovers (
                id INTEGER PRIMARY KEY AUTOINCREMENT, booking_id INTEGER NOT NULL UNIQUE,
                handed_by TEXT NOT NULL, receiver_name TEXT NOT NULL,
                initial_condition TEXT NOT NULL, note TEXT DEFAULT '',
                handed_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (booking_id) REFERENCES bookings(id)
            );
            CREATE TABLE IF NOT EXISTS maintenance (
                id INTEGER PRIMARY KEY AUTOINCREMENT, equipment_id INTEGER NOT NULL,
                maintenance_date TEXT NOT NULL, description TEXT NOT NULL,
                next_calibration TEXT, status TEXT NOT NULL DEFAULT 'Terjadwal',
                FOREIGN KEY (equipment_id) REFERENCES equipment(id)
            );
            CREATE TABLE IF NOT EXISTS survey_packages (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL UNIQUE,
                description TEXT DEFAULT '', active INTEGER NOT NULL DEFAULT 1
            );
            CREATE TABLE IF NOT EXISTS survey_package_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT, package_id INTEGER NOT NULL,
                equipment_id INTEGER NOT NULL, quantity INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (package_id) REFERENCES survey_packages(id) ON DELETE CASCADE,
                FOREIGN KEY (equipment_id) REFERENCES equipment(id)
            );
            """)
            # Migrasi kolom tambahan dilakukan secara ADD COLUMN agar isi tabel lama tidak hilang.
            self._ensure_columns(conn, "bookings", {
                "advisor_name": "TEXT DEFAULT ''", "request_type": "TEXT DEFAULT 'Pribadi'",
                "field_location": "TEXT DEFAULT ''", "team_members": "TEXT DEFAULT ''",
                "assignment_letter": "TEXT DEFAULT ''", "picked_up": "INTEGER NOT NULL DEFAULT 0",
                "late_flag": "INTEGER NOT NULL DEFAULT 0"
            })
            self._ensure_columns(conn, "equipment", {
                "unit_code": "TEXT DEFAULT ''", "specification": "TEXT DEFAULT ''",
                "status": "TEXT NOT NULL DEFAULT 'Tersedia'", "usage_guide": "TEXT DEFAULT ''",
                "photo_path": "TEXT DEFAULT ''"
            })
            if conn.execute("SELECT COUNT(*) FROM equipment").fetchone()[0] == 0:
                conn.executemany("INSERT INTO equipment(name,total_units,lab,unit_code,specification,status) VALUES(?,?,?,?,?,?)", [
                    ("Resistivitymeter",3,"Lab Geolistrik","GEO-RES-001","Alat ukur resistivitas bawah permukaan","Tersedia"),
                    ("Geophone",8,"Lab Seismik","SIS-GEO-001","Sensor gelombang seismik","Tersedia"),
                    ("Komputer Workstation",12,"Lab Komputasi","KOM-PC-001","Komputer pengolahan data","Tersedia"),
                    ("GPS Geodetik",4,"Lab Petrofisika","GEO-GPS-001","Perangkat penentuan posisi","Tersedia"),
                    ("Magnetometer PPM",3,"Lab Petrofisika","GEO-MAG-001","Alat ukur medan magnet","Tersedia")
                ])
            # Akun demo dibuat hanya bila belum ada; password disimpan dalam bentuk hash.
            if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
                demo_users = [
                    ("admin", "Administrator SiLab", self._hash_password("admin123"), "admin"),
                    ("laboran", "Laboran Geofisika", self._hash_password("lab12345"), "laboran"),
                    ("dosen", "Dosen Pembimbing", self._hash_password("dosen123"), "dosen"),
                    ("mahasiswa", "Mahasiswa Demo", self._hash_password("mhs12345"), "mahasiswa")
                ]
                conn.executemany("INSERT INTO users(username,full_name,password_hash,role) VALUES(?,?,?,?)", demo_users)
            if conn.execute("SELECT COUNT(*) FROM survey_packages").fetchone()[0] == 0:
                conn.execute("INSERT INTO survey_packages(name,description) VALUES(?,?)", ("Geolistrik", "Paket dasar survei geolistrik"))
                pid = conn.execute("SELECT id FROM survey_packages WHERE name='Geolistrik'").fetchone()[0]
                for equipment_name, qty in [("Resistivitymeter",1),("GPS Geodetik",1)]:
                    eq = conn.execute("SELECT id FROM equipment WHERE name=?", (equipment_name,)).fetchone()
                    if eq:
                        conn.execute("INSERT INTO survey_package_items(package_id,equipment_id,quantity) VALUES(?,?,?)", (pid,eq[0],qty))

    @staticmethod
    def _ensure_columns(conn, table, definitions):
        existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        for name, definition in definitions.items():
            if name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")

    def authenticate(self, username, password):
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE username=? AND active=1", (username.strip(),)).fetchone()
        if row and self._verify_password(password, row["password_hash"]):
            return {"id": row["id"], "username": row["username"], "name": row["full_name"], "role": row["role"]}
        return None

    def create_user(self, username, full_name, password, role):
        if len(password) < 8:
            raise ValueError("Kata sandi minimal 8 karakter.")
        with self.connect() as conn:
            conn.execute("INSERT INTO users(username,full_name,password_hash,role) VALUES(?,?,?,?)",
                         (username.strip(), full_name.strip(), self._hash_password(password), role))

    def get_users(self):
        with self.connect() as conn:
            return [dict(x) for x in conn.execute("SELECT id,username,full_name,role,active,created_at FROM users ORDER BY full_name")]

    def get_equipment(self, active_only=False):
        sql = "SELECT * FROM equipment" + (" WHERE status='Tersedia'" if active_only else "") + " ORDER BY lab,name"
        with self.connect() as conn:
            return [dict(x) for x in conn.execute(sql)]

    def save_equipment(self, name, total_units, lab, unit_code="", specification="", status="Tersedia", usage_guide=""):
        with self.connect() as conn:
            conn.execute("""INSERT INTO equipment(name,total_units,lab,unit_code,specification,status,usage_guide)
                VALUES(?,?,?,?,?,?,?) ON CONFLICT(name) DO UPDATE SET total_units=excluded.total_units,
                lab=excluded.lab,unit_code=excluded.unit_code,specification=excluded.specification,
                status=excluded.status,usage_guide=excluded.usage_guide""",
                (name.strip(), int(total_units), lab, unit_code.strip(), specification.strip(), status, usage_guide.strip()))

    def get_bookings(self, start_date=None, end_date=None, statuses=None, borrower=None):
        query, params = "SELECT * FROM bookings WHERE 1=1", []
        if start_date: query += " AND date >= ?"; params.append(start_date)
        if end_date: query += " AND date <= ?"; params.append(end_date)
        if statuses:
            query += " AND status IN (" + ",".join("?" for _ in statuses) + ")"; params.extend(statuses)
        if borrower: query += " AND borrower = ?"; params.append(borrower)
        query += " ORDER BY date,start_time,id"
        with self.connect() as conn:
            return [dict(x) for x in conn.execute(query, params).fetchall()]

    def insert_booking(self, values):
        with self.connect() as conn:
            cur = conn.execute("""INSERT INTO bookings(borrower,lab,date,start_time,end_time,equipment,quantity,purpose,status,
                advisor_name,request_type,field_location,team_members,assignment_letter)
               VALUES(:borrower,:lab,:booking_date,:start_time,:end_time,
       :equipment,:quantity,:purpose,'Menunggu',
       :advisor_name,:request_type,:field_location,
       :team_members,:assignment_letter)""", values)
            return cur.lastrowid

    def update_booking_status(self, booking_id, status, note=""):
        with self.connect() as conn:
            conn.execute("UPDATE bookings SET status=?,approval_note=? WHERE id=?", (status,note,booking_id))

    def equipment_total(self, name):
        with self.connect() as conn:
            row = conn.execute("SELECT total_units FROM equipment WHERE name=? AND status='Tersedia'", (name,)).fetchone()
            return int(row[0]) if row else 0

    def save_handover(self, booking_id, handed_by, receiver_name, initial_condition, note):
        with self.connect() as conn:
            conn.execute("INSERT OR REPLACE INTO handovers(booking_id,handed_by,receiver_name,initial_condition,note) VALUES(?,?,?,?,?)",
                         (booking_id,handed_by,receiver_name,initial_condition,note))
            conn.execute("UPDATE bookings SET picked_up=1 WHERE id=?", (booking_id,))

    def has_handover(self, booking_id):
        with self.connect() as conn:
            return conn.execute("SELECT 1 FROM handovers WHERE booking_id=?", (booking_id,)).fetchone() is not None

    def save_return(self, booking_id, checklist, condition, note):
        with self.connect() as conn:
            conn.execute("INSERT OR REPLACE INTO returns(booking_id,checklist,condition,note) VALUES(?,?,?,?)",
                         (booking_id,json.dumps(checklist,ensure_ascii=False),condition,note))
            status = "Selesai" if condition == "Baik" and all(checklist) else "Bermasalah"
            conn.execute("UPDATE bookings SET returned=1,status=?,late_flag=CASE WHEN date < date('now') THEN 1 ELSE late_flag END WHERE id=?", (status,booking_id))

    def save_maintenance(self, equipment_id, maintenance_date, description, next_calibration, status):
        with self.connect() as conn:
            conn.execute("INSERT INTO maintenance(equipment_id,maintenance_date,description,next_calibration,status) VALUES(?,?,?,?,?)",
                         (equipment_id,maintenance_date,description,next_calibration,status))
            if status in ("Dalam perawatan", "Kalibrasi"):
                conn.execute("UPDATE equipment SET status='Perawatan' WHERE id=?", (equipment_id,))

    def get_maintenance(self):
        with self.connect() as conn:
            return [dict(x) for x in conn.execute("""SELECT m.*,e.name AS equipment_name FROM maintenance m
                JOIN equipment e ON e.id=m.equipment_id ORDER BY maintenance_date DESC""")]

    def get_packages(self):
        with self.connect() as conn:
            return [dict(x) for x in conn.execute("SELECT * FROM survey_packages WHERE active=1 ORDER BY name")]

    def get_package_items(self, package_id):
        with self.connect() as conn:
            return [dict(x) for x in conn.execute("""SELECT e.name,spi.quantity FROM survey_package_items spi
                JOIN equipment e ON e.id=spi.equipment_id WHERE spi.package_id=?""", (package_id,))]
