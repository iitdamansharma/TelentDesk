"""Populate the local workspace with fictional employees, attendance and leave."""
from datetime import date, timedelta

from .config import Settings
from .db import connect, init_db, now
from .policy import working_days

TEAM = [
    ('Maya Chen', 'Engineering', 'Senior Engineer', 'Employee', 'B3'),
    ('Arjun Mehta', 'Engineering', 'Engineering Manager', 'Manager', 'B4'),
    ('Nadia Reed', 'People Operations', 'People Partner', 'HR', 'B3'),
    ('Elena Novak', 'Design', 'Product Designer', 'Employee', 'B2'),
    ('Jordan Ellis', 'Operations', 'Operations Lead', 'Manager', 'B4'),
    ('Linh Tran', 'Support', 'Support Specialist', 'Employee', 'B2'),
    ('Samira Khan', 'Engineering', 'QA Analyst', 'Employee', 'B2'),
    ('Noah Patel', 'Operations', 'Facilities Associate', 'Labor category', 'B1'),
    ('Olivia Garcia', 'Design', 'Design Director', 'VP', 'B5'),
    ('Theo Martin', 'Support', 'Customer Success Manager', 'Manager', 'B4'),
    ('Imani Brown', 'People Operations', 'Talent Coordinator', 'HR', 'B2'),
    ('Mateo Silva', 'Engineering', 'Platform Engineer', 'Employee', 'B3'),
]


def main():
    settings = Settings.load()
    init_db(settings.db_path)
    today = date.today()
    days = list(working_days(today - timedelta(days=9), today))
    upcoming = list(working_days(today, today + timedelta(days=35)))
    count = 0
    with connect(settings.db_path) as db:
        db.execute('BEGIN IMMEDIATE')
        actor = db.execute("SELECT id FROM hr_users WHERE role='hr' ORDER BY id LIMIT 1").fetchone()
        if not actor:
            raise SystemExit('Create an HR account first with python -m app.cli create-user hr@example.com.')
        for i, (name, department, title, level, band) in enumerate(TEAM):
            email = name.casefold().replace(' ', '.') + '@example.com'
            stamp = now()
            result = db.execute('''INSERT INTO employees(name,email,department,title,level,band,joined_on,created_at)
                VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(email) DO NOTHING''',
                                (name, email, department, title, level, band, (today - timedelta(days=70 + i * 9)).isoformat(), stamp))
            if not result.rowcount:
                continue
            count += 1
            employee_id = result.lastrowid
            for j, day in enumerate(days):
                if (i + j * 3) % 17 == 0:
                    continue
                status = 'Absent' if (i + j * 2) % 9 == 0 else 'Present'
                db.execute('INSERT INTO attendance VALUES(?,?,?,?,?)', (employee_id, day.isoformat(), status, stamp, actor['id']))
            if i < 5:
                day = upcoming[i].isoformat()
                status = ['Pending', 'Approved', 'Pending', 'Rejected', 'Approved'][i]
                category = ['Earned Leave', 'Casual Leave', 'Hospitality Leave'][i % 3]
                db.execute('''INSERT INTO leave_requests(employee_id,category,start_date,end_date,working_days,note,status,created_by,created_at,updated_at,decided_by)
                    VALUES(?,?,?,?,1,?,?,?,?,?,?)''', (employee_id, category, day, day, 'Fictional assessment example', status,
                                                       actor['id'], stamp, stamp, actor['id'] if status != 'Pending' else None))
    print(f'Added {count} fictional employees and their sample records. No demo passwords were created.')


if __name__ == '__main__':
    main()
