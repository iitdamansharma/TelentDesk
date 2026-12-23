from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.auth import hash_password
from app.config import Settings
from app.db import connect, init_db
from app.main import create_app
from app.policy import HOLIDAYS, earned_days, working_days

W = {'X-HRMS-Request': '1'}
HR = {'email': 'hr@example.com', 'password': 'local-hr-test-2026'}
PASSWORD = 'local-employee-test-2026'
BASE = {'name': 'Maya Chen', 'email': 'maya@example.com', 'department': 'Engineering', 'title': 'Engineer', 'level': 'Employee', 'band': 'B2', 'joined_on': (date.today() - timedelta(days=120)).isoformat()}


def sign_in(client, credentials=HR):
    response = client.post('/api/auth/login', json=credentials, headers=W)
    assert response.status_code == 200, response.text
    return response.json()['user']


def add(client, values):
    response = client.post('/api/people/employees', json=values, headers=W)
    assert response.status_code == 201, response.text
    return response.json()['id']


@pytest.fixture
def portal(tmp_path):
    settings = Settings(db_path=tmp_path / 'people.sqlite3')
    app = create_app(settings)
    with TestClient(app, base_url='http://localhost') as client:
        with connect(settings.db_path) as db:
            db.execute('INSERT INTO hr_users(email,password_hash) VALUES (?,?)', (HR['email'], hash_password(HR['password'])))
        assert sign_in(client)['role'] == 'hr'
        yield client, app


def test_employee_attendance_and_archive_crud(portal):
    hr, _ = portal
    employee = add(hr, BASE)
    assert hr.post('/api/people/employees', json=BASE, headers=W).status_code == 409
    updated = hr.patch(f'/api/people/employees/{employee}', json={**BASE, 'title': 'Senior Engineer'}, headers=W)
    assert updated.json()['title'] == 'Senior Engineer'
    today = date.today().isoformat()
    base_path = '/api/people'
    assert hr.get(f'{base_path}/overview').json()['unmarked'] == 1
    for mark, metric in [('Present', 'present'), ('Absent', 'absent'), (None, 'unmarked'), ('Present', 'present')]:
        response = hr.put(f'{base_path}/attendance/{today}', json={'entries': [{'employee_id': employee, 'status': mark}]}, headers=W)
        assert response.status_code == 200, response.text
        assert response.json()['entries'][0]['status'] == mark
        assert hr.get(f'{base_path}/overview').json()[metric] == 1
    assert hr.patch(f'{base_path}/employees/{employee}', json={**BASE, 'joined_on': date.today().isoformat()}, headers=W).status_code == 409
    assert hr.delete(f'{base_path}/employees/{employee}', headers=W).status_code == 204
    assert not hr.get(f'{base_path}/employees').json()
    assert hr.get(f'{base_path}/employees?include_archived=true').json()[0]['active'] is False
    assert hr.patch(f'{base_path}/employees/{employee}', json=BASE, headers=W).json()['active'] is True
    assert hr.get(f'{base_path}/attendance').json()['entries'][0]['status'] == 'Present'


def test_employee_leave_permissions_edit_and_decisions(portal):
    hr, app = portal
    owner = add(hr, {**BASE, 'password': PASSWORD})
    other = add(hr, {**BASE, 'name': 'Theo Martin', 'email': 'theo@example.com'})
    days = list(working_days(date.today() + timedelta(days=1), date.today() + timedelta(days=30)))
    with TestClient(app, base_url='http://localhost') as employee:
        assert sign_in(employee, {'email': BASE['email'], 'password': PASSWORD})['employee_id'] == owner
        assert employee.get('/api/jobs').status_code == 403
        assert employee.get('/api/people/employees').status_code == 403
        assert employee.get('/api/people/attendance').status_code == 403
        assert employee.get(f'/api/people/leave?employee_id={other}').status_code == 403
        body = {'category': 'Earned Leave', 'start_date': days[0].isoformat(), 'end_date': days[0].isoformat()}
        assert employee.post('/api/people/leave', json={**body, 'employee_id': other}, headers=W).status_code == 403
        private = hr.post('/api/people/leave', json={**body, 'employee_id': other}, headers=W).json()
        created = employee.post('/api/people/leave', json=body, headers=W)
        assert created.status_code == 201, created.text
        item = created.json()
        assert item['status'] == 'Pending' and item['working_days'] == 1
        month = item['start_date'][:7]
        assert [r['id'] for r in employee.get(f'/api/people/leave?month={month}').json()['requests']] == [item['id']]
        assert employee.patch(f"/api/people/leave/{private['id']}", json=body, headers=W).status_code == 404
        assert employee.post('/api/people/leave', json=body, headers=W).status_code == 409
        path = f"/api/people/leave/{item['id']}"
        assert employee.patch(path, json={**body, 'note': 'Updated'}, headers=W).json()['note'] == 'Updated'
        assert employee.post(f'{path}/decision', json={'action': 'approve'}, headers=W).status_code == 403
        assert hr.post(f'{path}/decision', json={'action': 'approve'}, headers=W).json()['status'] == 'Approved'
        assert employee.patch(path, json=body, headers=W).status_code == 409
        assert hr.post(f'{path}/decision', json={'action': 'cancel'}, headers=W).json()['status'] == 'Cancelled'
        assert employee.get(f'/api/people/leave?month={month}').json()['balances'][0]['reserved'] == 0
        hr.delete(f'/api/people/employees/{owner}', headers=W)
        assert employee.get('/api/auth/session').status_code == 401


def test_policy_calendar_balances_and_assistant(portal):
    hr, _ = portal
    assert len(HOLIDAYS) == 21
    assert earned_days(date(2026, 4, 3), date(2026, 5, 16)) == 3
    owner = add(hr, BASE)
    start = (date.today().replace(day=1) + timedelta(days=35)).replace(day=1)
    end = (start + timedelta(days=35)).replace(day=1) - timedelta(days=1)
    future = list(working_days(start, end))
    body = {'category': 'Casual Leave', 'employee_id': owner, 'start_date': future[0].isoformat(), 'end_date': future[2].isoformat()}
    response = hr.post('/api/people/leave', json=body, headers=W)
    assert response.status_code == 422 and 'Only 2 Casual Leave' in response.json()['detail']
    body['end_date'] = future[1].isoformat()
    request = hr.post('/api/people/leave', json=body, headers=W).json()
    month = start.strftime('%Y-%m')
    balances = hr.get(f'/api/people/leave?month={month}&employee_id={owner}').json()['balances']
    assert balances[1]['available'] == 0 and balances[2]['allowance'] == 15
    assert hr.post(f"/api/people/leave/{request['id']}/decision", json={'action': 'reject'}, headers=W).json()['status'] == 'Rejected'
    assert hr.get(f'/api/people/leave?month={month}&employee_id={owner}').json()['balances'][1]['available'] == 2
    profile = {'level': 'VP', 'band': 'B5', 'question': 'How do I earn leave and how many holidays do we get?'}
    reply = hr.post('/api/people/assistant', json=profile, headers=W).json()
    assert reply['mode'] == 'Local policy demo' and '16th' in reply['answer'] and '21 holiday' in reply['answer']
    assert hr.post('/api/people/assistant', json={**profile, 'question': 'What is my insurance premium?'}, headers=W).json()['outcome'] == 'refused'


def test_existing_hr_accounts_migrate(tmp_path):
    path = tmp_path / 'previous.sqlite3'
    with connect(path) as db:
        db.execute('CREATE TABLE hr_users (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE, password_hash TEXT NOT NULL)')
        db.execute('INSERT INTO hr_users(email,password_hash) VALUES(?,?)', ('existing@example.com', 'unchanged'))
    init_db(path)
    init_db(path)
    with connect(path) as db:
        assert tuple(db.execute('SELECT role,employee_id,password_hash FROM hr_users').fetchone()) == ('hr', None, 'unchanged')
