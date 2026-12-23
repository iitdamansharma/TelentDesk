SCHEMA = '''
CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL COLLATE NOCASE UNIQUE,
    department TEXT NOT NULL,
    title TEXT NOT NULL,
    level TEXT NOT NULL CHECK(level IN ('Employee','Manager','VP','HR','Labor category')),
    band TEXT NOT NULL CHECK(band IN ('B1','B2','B3','B4','B5')),
    joined_on TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS attendance (
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    day TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('Present','Absent')),
    updated_at TEXT NOT NULL,
    updated_by INTEGER NOT NULL REFERENCES hr_users(id),
    PRIMARY KEY(employee_id,day)
);
CREATE INDEX IF NOT EXISTS attendance_by_day ON attendance(day);
CREATE TABLE IF NOT EXISTS leave_requests (
    id INTEGER PRIMARY KEY,
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    category TEXT NOT NULL CHECK(category IN ('Earned Leave','Casual Leave','Hospitality Leave')),
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    working_days INTEGER NOT NULL CHECK(working_days > 0),
    note TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Pending' CHECK(status IN ('Pending','Approved','Rejected','Cancelled')),
    created_by INTEGER NOT NULL REFERENCES hr_users(id),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    decided_by INTEGER REFERENCES hr_users(id)
);
CREATE INDEX IF NOT EXISTS leave_by_employee_dates ON leave_requests(employee_id,start_date,end_date);
CREATE TABLE IF NOT EXISTS assistant_threads (
    id TEXT PRIMARY KEY,
    account_id INTEGER NOT NULL REFERENCES hr_users(id) ON DELETE CASCADE,
    level TEXT NOT NULL,
    band TEXT NOT NULL,
    last_topics TEXT NOT NULL,
    summary_topics TEXT NOT NULL,
    estimate INTEGER NOT NULL,
    compact_count INTEGER NOT NULL,
    version INTEGER NOT NULL,
    expires_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS assistant_thread_owner ON assistant_threads(account_id,expires_at);
CREATE INDEX IF NOT EXISTS assistant_thread_expiry ON assistant_threads(expires_at);
'''


def init_people(db):
    db.executescript(SCHEMA)
    # Preserve accounts from the original recruiting-only version.
    db.execute('BEGIN IMMEDIATE')
    columns = {row['name'] for row in db.execute('PRAGMA table_info(hr_users)')}
    if 'role' not in columns:
        db.execute("ALTER TABLE hr_users ADD COLUMN role TEXT NOT NULL DEFAULT 'hr' CHECK(role IN ('hr','employee'))")
    if 'employee_id' not in columns:
        db.execute('ALTER TABLE hr_users ADD COLUMN employee_id INTEGER REFERENCES employees(id)')
    db.execute('CREATE UNIQUE INDEX IF NOT EXISTS account_by_employee ON hr_users(employee_id)')
