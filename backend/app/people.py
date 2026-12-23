import calendar
import sqlite3
from collections import Counter
from datetime import date, timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field, StringConstraints

from .access import Account, HR, WRITE
from .auth import hash_password
from .db import connect, now
from .policy import CATEGORIES, limit, month_holidays, period, usage, working_days

router = APIRouter(prefix='/api/people', tags=['People operations'])
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Month = Annotated[str, StringConstraints(pattern=r'^\d{4}-(0[1-9]|1[0-2])$')]
Level = Literal['Employee', 'Manager', 'VP', 'HR', 'Labor category']
Band = Literal['B1', 'B2', 'B3', 'B4', 'B5']
Category = Literal['Earned Leave', 'Casual Leave', 'Hospitality Leave']
AttendanceStatus = Literal['Present', 'Absent']
YEAR_MIN = 1900
ATTENDANCE_SQL = '''SELECT e.id AS employee_id, e.name,e.department,e.title, a.status,a.updated_at
    FROM employees e LEFT JOIN attendance a ON a.employee_id=e.id AND a.day=?
    WHERE e.active=1 AND e.joined_on<=? ORDER BY e.name COLLATE NOCASE'''
EMPLOYEE_SQL = '''SELECT e.*, EXISTS(SELECT 1 FROM hr_users u WHERE u.employee_id=e.id) AS has_login FROM employees e'''
LEAVE_SQL = '''SELECT l.*,e.name AS employee_name,e.department FROM leave_requests l JOIN employees e ON e.id=l.employee_id'''
RESERVED_SQL = '''SELECT id,category,start_date,end_date FROM leave_requests
    WHERE employee_id=? AND status IN ('Pending','Approved')'''


class EmployeeInput(BaseModel):
    name: RequiredText
    email: EmailStr
    department: RequiredText
    title: RequiredText
    level: Level
    band: Band
    joined_on: date
    active: bool = True
    password: str | None = Field(default=None, min_length=12, max_length=128)


class AttendanceEntry(BaseModel):
    employee_id: int = Field(gt=0)
    status: AttendanceStatus | None


class AttendanceInput(BaseModel):
    entries: list[AttendanceEntry] = Field(min_length=1, max_length=500)


class LeaveInput(BaseModel):
    employee_id: int | None = Field(default=None, gt=0)
    category: Category
    start_date: date
    end_date: date
    note: str = Field(default='', max_length=1000)


class DecisionInput(BaseModel):
    action: Literal['approve', 'reject', 'cancel']


def db_for(request):
    return connect(request.app.state.settings.db_path)


def check_day(day):
    if day.year < YEAR_MIN or day.year > 2100:
        raise HTTPException(422, 'Choose a date between 1900 and 2100.')


def month_bounds(value):
    if value and not 1900 <= int(value[:4]) <= 2100:
        raise HTTPException(422, 'Choose a year from 1900 to 2100.')
    first = date.fromisoformat(value + '-01') if value else date.today().replace(day=1)
    check_day(first)
    return first, first.replace(day=calendar.monthrange(first.year, first.month)[1])


def public_employee(row):
    return {**dict(row), 'active': bool(row['active']), 'has_login': bool(row['has_login'])}


def account_employee(account, requested):
    if account['role'] == 'hr':
        return requested
    if requested is not None and requested != account['employee_id']:
        raise HTTPException(403, 'You can only manage your own leave requests.')
    return account['employee_id']


def get_employee(db, employee_id, active_only=False):
    row = db.execute(EMPLOYEE_SQL + ' WHERE e.id=?', (employee_id,)).fetchone()
    if not row or (active_only and not row['active']):
        raise HTTPException(404, 'Active employee not found.' if active_only else 'Employee not found.')
    return row


def save_employee(db, payload, employee_id=None):
    check_day(payload.joined_on)
    if payload.joined_on > date.today():
        raise HTTPException(422, 'The start date cannot be in the future.')
    email = str(payload.email).casefold()
    password = hash_password(payload.password) if payload.password else None
    values = (payload.name, email, payload.department, payload.title, payload.level, payload.band, payload.joined_on.isoformat(), int(payload.active))
    db.execute('BEGIN IMMEDIATE')
    try:
        if employee_id is None:
            employee_id = db.execute('''INSERT INTO employees(name,email,department,title,level,band,joined_on,active,created_at)
                VALUES(?,?,?,?,?,?,?,?,?)''', (*values, now())).lastrowid
        else:
            previous = get_employee(db, employee_id)
            if previous['joined_on'] != payload.joined_on.isoformat():
                records_exist = db.execute('''SELECT 1 FROM attendance WHERE employee_id=? UNION ALL
                    SELECT 1 FROM leave_requests WHERE employee_id=? LIMIT 1''', (employee_id, employee_id)).fetchone()
                if records_exist:
                    raise HTTPException(409, 'The start date cannot change once attendance or leave is recorded.')
            db.execute('''UPDATE employees SET name=?,email=?,department=?,title=?,level=?,band=?,joined_on=?,active=? WHERE id=?''', (*values, employee_id))
        login = db.execute('SELECT id FROM hr_users WHERE employee_id=?', (employee_id,)).fetchone()
        if login:
            db.execute('UPDATE hr_users SET email=?,password_hash=COALESCE(?,password_hash) WHERE id=?', (email, password, login['id']))
            if password or not payload.active:
                db.execute('DELETE FROM sessions WHERE user_id=?', (login['id'],))
        elif password:
            db.execute("INSERT INTO hr_users(email,password_hash,role,employee_id) VALUES(?,?,'employee',?)", (email, password, employee_id))
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, 'That email is already assigned to an employee or login.') from exc
    return public_employee(get_employee(db, employee_id))


@router.get('/employees')
def employees(request: Request, _hr: HR, include_archived: bool = False):
    with db_for(request) as db:
        where = '' if include_archived else ' WHERE e.active=1'
        return [public_employee(row) for row in db.execute(EMPLOYEE_SQL + where + ' ORDER BY e.active DESC,e.name COLLATE NOCASE')]


@router.post('/employees', status_code=201, dependencies=WRITE)
def add_employee(request: Request, payload: EmployeeInput, _hr: HR):
    with db_for(request) as db:
        return save_employee(db, payload)


@router.patch('/employees/{employee_id}', dependencies=WRITE)
def update_employee(request: Request, employee_id: int, payload: EmployeeInput, _hr: HR):
    with db_for(request) as db:
        return save_employee(db, payload, employee_id)


@router.delete('/employees/{employee_id}', status_code=204, dependencies=WRITE)
def archive_employee(request: Request, employee_id: int, _hr: HR):
    with db_for(request) as db:
        get_employee(db, employee_id)
        db.execute('UPDATE employees SET active=0 WHERE id=?', (employee_id,))
        db.execute('DELETE FROM sessions WHERE user_id=(SELECT id FROM hr_users WHERE employee_id=?)', (employee_id,))


def sheet(db, day):
    key = day.isoformat()
    return [dict(row) for row in db.execute(ATTENDANCE_SQL, (key, key))]


@router.get('/attendance')
def attendance(request: Request, _hr: HR, day: date | None = None):
    day = day or date.today()
    check_day(day)
    with db_for(request) as db:
        return {'day': day, 'entries': sheet(db, day)}


@router.put('/attendance/{day}', dependencies=WRITE)
def save_attendance(request: Request, day: date, payload: AttendanceInput, hr: HR):
    check_day(day)
    if day > date.today():
        raise HTTPException(422, 'Attendance cannot be recorded for a future day.')
    key = day.isoformat()
    ids = {entry.employee_id for entry in payload.entries}
    if len(ids) != len(payload.entries):
        raise HTTPException(422, 'Each employee can only appear once per attendance update.')
    with db_for(request) as db:
        db.execute('BEGIN IMMEDIATE')
        allowed = {row['employee_id'] for row in sheet(db, day)}
        if not ids <= allowed:
            raise HTTPException(422, 'One or more employees were not active on the selected day.')
        stamp = now()
        for entry in payload.entries:
            if entry.status is None:
                db.execute('DELETE FROM attendance WHERE employee_id=? AND day=?', (entry.employee_id, key))
            else:
                db.execute('''INSERT INTO attendance(employee_id,day,status,updated_at,updated_by) VALUES(?,?,?,?,?)
                    ON CONFLICT(employee_id,day) DO UPDATE SET status=excluded.status,updated_at=excluded.updated_at,updated_by=excluded.updated_by''',
                           (entry.employee_id, key, entry.status, stamp, hr['id']))
        return {'day': day, 'entries': sheet(db, day)}


@router.get('/overview')
def overview(request: Request, _hr: HR, day: date | None = None):
    day = day or date.today()
    check_day(day)
    with db_for(request) as db:
        entries = sheet(db, day)
        counts = Counter(row['status'] for row in entries)
        first = (day - timedelta(days=6)).isoformat()
        activity = {row['day']: dict(row) for row in db.execute('''SELECT a.day,
            SUM(a.status='Present') AS present,SUM(a.status='Absent') AS absent
            FROM attendance a JOIN employees e ON e.id=a.employee_id
            WHERE e.active=1 AND a.day BETWEEN ? AND ? GROUP BY a.day''', (first, day.isoformat()))}
        trend = []
        for offset in range(6, -1, -1):
            key = (day - timedelta(days=offset)).isoformat()
            trend.append(activity.get(key, {'day': key, 'present': 0, 'absent': 0}))
        pending = db.execute('SELECT COUNT(*) FROM leave_requests WHERE status=\'Pending\'').fetchone()[0]
        departments = Counter(row['department'] for row in entries)
        return {'day': day, 'employees': len(entries), 'present': counts['Present'], 'absent': counts['Absent'],
                'unmarked': counts[None], 'pending_leave': pending, 'trend': trend,
                'departments': [{'name': name, 'count': count} for name, count in departments.most_common()]}


def reserved(db, employee_id, exclude=None):
    return db.execute(RESERVED_SQL + (' AND id!=?' if exclude is not None else ''),
                      (employee_id, exclude) if exclude is not None else (employee_id,)).fetchall()


def balance_for(db, employee, reference):
    used = usage(reserved(db, employee['id']))
    joined = date.fromisoformat(employee['joined_on'])
    result = []
    for category in CATEGORIES:
        allowance = limit(category, joined, date.today())
        days = used[category, period(category, reference)]
        result.append({'category': category, 'allowance': allowance, 'reserved': days, 'available': max(allowance - days, 0)})
    return result


@router.get('/leave')
def get_leave(request: Request, account: Account, month: Month | None = None, employee_id: int | None = None):
    first, last = month_bounds(month)
    owner = account_employee(account, employee_id)
    args = [last.isoformat(), first.isoformat()]
    where = ' WHERE l.start_date<=? AND l.end_date>=?'
    if owner is not None:
        where += ' AND l.employee_id=?'
        args.append(owner)
    with db_for(request) as db:
        items = [dict(row) for row in db.execute(LEAVE_SQL + where + ' ORDER BY l.start_date,l.id DESC', args)]
        balances = balance_for(db, get_employee(db, owner), first) if owner is not None else []
    return {'month': first.strftime('%Y-%m'), 'requests': items, 'balances': balances, 'holidays': month_holidays(first, last)}


def validate_leave(db, employee, payload, exclude=None):
    start, end = payload.start_date, payload.end_date
    check_day(start)
    check_day(end)
    today = date.today()
    if start < today or end < start or (end - start).days > 90 or start > today + timedelta(days=365):
        raise HTTPException(422, 'Choose a future or current start date within a year, and a valid range of up to 91 calendar days.')
    days = tuple(working_days(start, end))
    if not days:
        raise HTTPException(422, 'Select at least one working day. Weekends and company holidays do not count.')
    existing = reserved(db, employee['id'], exclude)
    wanted = set(days)
    for item in existing:
        if wanted.intersection(working_days(date.fromisoformat(item['start_date']), date.fromisoformat(item['end_date']))):
            raise HTTPException(409, 'The date range overlaps another pending or approved leave request.')
    used = usage(existing)
    added = Counter(period(payload.category, day) for day in days)
    allowance = limit(payload.category, date.fromisoformat(employee['joined_on']), today)
    for window, count in added.items():
        available = max(allowance - used[payload.category, window], 0)
        if count > available:
            suffix = '' if window == 'all' else f' for {window}'
            raise HTTPException(422, f'Only {available} {payload.category} working day(s) available{suffix}.')
    return len(days)


def get_leave_row(db, leave_id, account):
    row = db.execute(LEAVE_SQL + ' WHERE l.id=?', (leave_id,)).fetchone()
    if not row or (account['role'] != 'hr' and account['employee_id'] != row['employee_id']):
        raise HTTPException(404, 'Leave request not found.')
    return row


@router.post('/leave', status_code=201, dependencies=WRITE)
def apply_leave(request: Request, payload: LeaveInput, account: Account):
    owner = account_employee(account, payload.employee_id)
    if owner is None:
        raise HTTPException(422, 'Choose the employee for this request.')
    with db_for(request) as db:
        db.execute('BEGIN IMMEDIATE')
        employee = get_employee(db, owner, active_only=True)
        working = validate_leave(db, employee, payload)
        stamp = now()
        leave_id = db.execute('''INSERT INTO leave_requests(employee_id,category,start_date,end_date,working_days,note,created_by,created_at,updated_at)
            VALUES(?,?,?,?,?,?,?,?,?)''', (owner, payload.category, payload.start_date.isoformat(), payload.end_date.isoformat(), working,
                                          payload.note.strip(), account['id'], stamp, stamp)).lastrowid
        return dict(get_leave_row(db, leave_id, account))


@router.patch('/leave/{leave_id}', dependencies=WRITE)
def edit_leave(request: Request, leave_id: int, payload: LeaveInput, account: Account):
    with db_for(request) as db:
        db.execute('BEGIN IMMEDIATE')
        row = get_leave_row(db, leave_id, account)
        if row['status'] != 'Pending':
            raise HTTPException(409, 'Only pending requests can be edited.')
        if payload.employee_id is not None and payload.employee_id != row['employee_id']:
            raise HTTPException(422, 'The employee cannot be changed on a request.')
        employee = get_employee(db, row['employee_id'], active_only=True)
        working = validate_leave(db, employee, payload, leave_id)
        db.execute('''UPDATE leave_requests SET category=?,start_date=?,end_date=?,working_days=?,note=?,updated_at=? WHERE id=?''',
                   (payload.category, payload.start_date.isoformat(), payload.end_date.isoformat(), working, payload.note.strip(), now(), leave_id))
        return dict(get_leave_row(db, leave_id, account))


@router.post('/leave/{leave_id}/decision', dependencies=WRITE)
def decide_leave(request: Request, leave_id: int, payload: DecisionInput, account: Account):
    with db_for(request) as db:
        db.execute('BEGIN IMMEDIATE')
        row = get_leave_row(db, leave_id, account)
        operator_is_hr = account['role'] == 'hr'
        if payload.action in ('approve', 'reject') and not operator_is_hr:
            raise HTTPException(403, 'Only HR can approve or reject a leave request.')
        if row['status'] != 'Pending' and not (operator_is_hr and payload.action == 'cancel' and row['status'] == 'Approved'):
            raise HTTPException(409, 'This request is no longer eligible for that action.')
        if payload.action == 'approve':
            get_employee(db, row['employee_id'], active_only=True)
        status = {'approve': 'Approved', 'reject': 'Rejected', 'cancel': 'Cancelled'}[payload.action]
        db.execute('UPDATE leave_requests SET status=?,updated_at=?,decided_by=? WHERE id=?', (status, now(), account['id'], leave_id))
        return dict(get_leave_row(db, leave_id, account))
