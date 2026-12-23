from io import BytesIO

import pytest
from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from app.auth import SESSION_COOKIE, hash_password
from app.config import Settings
from app.db import connect
from app.main import create_app
from app.reviews import ProviderError, ReviewDraft

WRITE = {'X-HRMS-Request': '1'}
LOGIN = {'email': 'hr@example.com', 'password': 'test-passphrase-42'}
JOB = {'title': 'Backend Engineer', 'requirements': ['Python and FastAPI', 'Kubernetes']}
RESUME = 'Built Python and FastAPI endpoints.'


def make_docx(text=RESUME):
    doc = Document()
    doc.add_paragraph('Alex Morgan')
    doc.add_paragraph('alex@example.com | +1 (415) 555-0123')
    doc.add_paragraph(text)
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = 'Database'
    table.cell(0, 1).text = 'SQLite'
    stream = BytesIO()
    doc.save(stream)
    return stream.getvalue()


def make_pdf(with_text=True, encrypted=False):
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    if with_text:
        font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
        page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): font})})
        stream = DecodedStreamObject()
        stream.set_data(f'BT /F1 12 Tf 40 700 Td ({RESUME}) Tj ET'.encode())
        page[NameObject('/Contents')] = writer._add_object(stream)
    if encrypted:
        writer.encrypt('demo-only')
    output = BytesIO()
    writer.write(output)
    return output.getvalue()


@pytest.fixture
def portal(tmp_path):
    settings = Settings(db_path=tmp_path / 'portal.sqlite3', gemini_api_key='synthetic-test-key')
    calls = []

    def reviewer(_settings, requirements, segments):
        calls.append((requirements, segments))
        return ReviewDraft.model_validate({
            'summary': 'The resume describes Python API development.',
            'matches': [
                {'requirement_id': 2, 'assessment': 'Supported', 'quote': 'Deployed containers at scale.'},
                {'requirement_id': 1, 'assessment': 'Supported', 'quote': RESUME},
            ],
        })

    with TestClient(create_app(settings, reviewer), base_url='http://localhost') as client:
        with connect(settings.db_path) as db:
            db.execute('INSERT INTO hr_users(email, password_hash) VALUES (?, ?)', (LOGIN['email'], hash_password(LOGIN['password'])))
        yield client, settings, calls


def login(client):
    response = client.post('/api/auth/login', json=LOGIN, headers=WRITE)
    assert response.status_code == 200, response.text
    return response


def create_job(client, payload=JOB):
    response = client.post('/api/jobs', json=payload, headers=WRITE)
    assert response.status_code == 201, response.text
    return response.json()['id']


def upload(client, job_id, filename='resume.docx', content=None):
    return client.post('/api/applications', data={'job_id': job_id, 'candidate_name': 'Alex Morgan', 'candidate_email': 'alex@example.com'},
                       files={'file': (filename, make_docx() if content is None else content)}, headers=WRITE)


def test_hr_session_protects_data_and_logout_revokes_token(portal):
    client, settings, _ = portal
    assert client.get('/api/jobs').status_code == 401
    assert client.get('/api/applications').status_code == 401
    assert client.post('/api/auth/login', json=LOGIN).status_code == 403
    assert client.post('/api/auth/login', json={**LOGIN, 'password': 'wrong'}, headers=WRITE).status_code == 401
    response = login(client)
    cookie = response.headers['set-cookie']
    assert 'HttpOnly' in cookie and 'SameSite=strict' in cookie
    assert response.headers['cache-control'] == 'no-store'
    token = client.cookies[SESSION_COOKIE]
    with connect(settings.db_path) as db:
        assert db.execute('SELECT token_hash FROM sessions').fetchone()[0] != token
    assert client.get('/api/auth/session').json()['user']['email'] == LOGIN['email']
    assert client.post('/api/jobs', json=JOB).status_code == 403
    assert client.post('/api/auth/logout', headers=WRITE).status_code == 204
    client.cookies.set(SESSION_COOKIE, token)
    assert client.get('/api/jobs').status_code == 401


def test_docx_review_evidence_and_manual_status_persist(portal):
    client, settings, calls = portal
    login(client)
    job_id = create_job(client)
    uploaded = upload(client, job_id)
    assert uploaded.status_code == 201, uploaded.text
    app = uploaded.json()
    assert app['status'] == 'New' and app['ai_review'] is None
    assert app['resume_segments'][0]['page'] is None
    assert 'Database | SQLite' in app['resume_segments'][0]['text']
    assert app['history'][0]['to_status'] == 'New'
    assert calls == []
    path = f"/api/applications/{app['id']}"
    result = client.post(f'{path}/ai-review', headers=WRITE)
    assert result.status_code == 200, result.text
    first, second = result.json()['matches']
    assert (first['assessment'], first['quote'], first['evidence_warning']) == ('Supported', RESUME, None)
    assert (second['assessment'], second['quote']) == ('Not evidenced', '')
    assert 'could not be verified' in second['evidence_warning']
    sent_text = calls[0][1][0]['text']
    assert all(value not in sent_text for value in ('Alex Morgan', 'alex@example.com', '555-0123'))
    assert client.get(path).json()['status'] == 'New'
    assert client.get('/api/jobs').json()[0]['application_count'] == 1
    payload = {'status': 'Shortlisted', 'notes': 'Reviewed the cited API experience.', 'review_version': 0}
    saved = client.patch(path, json=payload, headers=WRITE)
    assert saved.status_code == 200, saved.text
    assert saved.json()['history'][0]['from_status'] == 'New'
    assert saved.json()['history'][0]['actor'] == LOGIN['email']
    assert client.patch(path, json=payload, headers=WRITE).status_code == 409
    assert len(client.get('/api/applications', params={'job_id': job_id, 'status': 'Shortlisted'}).json()) == 1
    assert client.get('/api/applications', params={'status': 'New'}).json() == []
    with TestClient(create_app(settings), base_url='http://localhost') as reopened:
        login(reopened)
        reloaded = reopened.get(path).json()
        assert reloaded['notes'] == payload['notes'] and reloaded['status'] == 'Shortlisted'
        assert reloaded['ai_review']['matches'][0]['quote'] == RESUME


def test_pdf_extracts_text_and_uses_real_source_page(portal):
    client, _, _ = portal
    login(client)
    response = upload(client, create_job(client), 'resume.PDF', make_pdf())
    assert response.status_code == 201, response.text
    application = response.json()
    assert application['resume_segments'] == [{'page': 1, 'text': RESUME}]
    result = client.post(f"/api/applications/{application['id']}/ai-review", headers=WRITE)
    assert result.status_code == 200, result.text
    assert result.json()['matches'][0]['page'] == 1


@pytest.mark.parametrize(('filename', 'content', 'status', 'message'), [
    ('resume.doc', b'legacy', 422, 'Legacy DOC'),
    ('resume.pdf', b'invalid', 422, 'appear to be a PDF'),
    ('resume.pdf', make_pdf(with_text=False), 422, 'No selectable resume text'),
    ('resume.pdf', make_pdf(encrypted=True), 422, 'Password-protected'),
    ('resume.docx', b'invalid', 422, 'appear to be a DOCX'),
    ('resume.docx', b'', 422, 'empty'),
    ('resume.pdf', b'X' * (8 * 1024 * 1024 + 1), 413, '8 MB'),
])
def test_invalid_upload_is_not_saved(portal, filename, content, status, message):
    client, _, _ = portal
    login(client)
    response = upload(client, create_job(client), filename, content)
    assert response.status_code == status, response.text
    assert message in response.json()['detail']
    assert client.get('/api/applications').json() == []


def test_job_validation(portal):
    client, _, _ = portal
    login(client)
    for requirements in ([], ['  '], ['FastAPI', 'fastapi']):
        response = client.post('/api/jobs', json={**JOB, 'requirements': requirements}, headers=WRITE)
        assert response.status_code == 422
    assert client.get('/api/jobs').json() == []


@pytest.mark.parametrize(('key', 'response_code'), [('', 503), ('synthetic-key', 502)])
def test_provider_failure_does_not_block_manual_review(tmp_path, key, response_code):
    settings = Settings(db_path=tmp_path / 'manual.sqlite3', gemini_api_key=key)

    def reviewer(*_args):
        raise ProviderError('Synthetic provider outage.')

    with TestClient(create_app(settings, reviewer), base_url='http://localhost') as client:
        with connect(settings.db_path) as db:
            db.execute('INSERT INTO hr_users(email, password_hash) VALUES (?, ?)', (LOGIN['email'], hash_password(LOGIN['password'])))
        login(client)
        app = upload(client, create_job(client)).json()
        path = f"/api/applications/{app['id']}"
        assert client.post(f'{path}/ai-review', headers=WRITE).status_code == response_code
        assert client.get(path).json()['ai_review'] is None
        assert client.patch(path, json={'status': 'Under Review', 'notes': 'Manual verification.', 'review_version': 0}, headers=WRITE).status_code == 200
