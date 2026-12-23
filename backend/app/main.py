import json
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, EmailStr, Field, StringConstraints, TypeAdapter, ValidationError, field_validator

from .access import Account, HR, WRITE
from .assistant import router as assistant_router
from .auth import SESSION_COOKIE, SESSION_SECONDS, hash_password, start_session, token_hash, verify_password
from .config import Settings
from .db import connect, init_db, now
from .people import router as people_router
from .security import API_HEADERS, RateLimit
from .resumes import MAX_FILE_BYTES, ResumeError, extract_resume, safe_filename
from .reviews import ProviderError, gemini_draft, minimize_resume, verify_review

Status = Literal['New', 'Under Review', 'Shortlisted', 'Rejected']
TrimmedTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Requirement = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
EMAIL = TypeAdapter(EmailStr)
APPLICATION_SELECT = '''SELECT a.id, a.job_id, a.candidate_id, a.filename, a.status, a.created_at,
    c.name AS candidate_name, c.email AS candidate_email, j.title AS job_title,
    EXISTS(SELECT 1 FROM ai_reviews r WHERE r.application_id = a.id) AS has_ai_review
    FROM applications a JOIN candidates c ON c.id = a.candidate_id JOIN jobs j ON j.id = a.job_id'''


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class JobInput(BaseModel):
    title: TrimmedTitle
    requirements: list[Requirement] = Field(min_length=1, max_length=20)

    @field_validator('requirements')
    @classmethod
    def unique_requirements(cls, requirements):
        if len({item.casefold() for item in requirements}) != len(requirements):
            raise ValueError('List each requirement only once.')
        return requirements


class ApplicationUpdate(BaseModel):
    status: Status
    notes: str = Field(max_length=3000)
    review_version: int = Field(ge=0)


User = HR


def job_response(row):
    job = dict(row)
    job['requirements'] = json.loads(job['requirements'])
    return job


def application_response(row):
    app = dict(row)
    app['has_ai_review'] = bool(app['has_ai_review'])
    return app


def get_review_record(db, app_id):
    row = db.execute(
        'SELECT id, model, result, created_at FROM ai_reviews WHERE application_id = ? ORDER BY id DESC LIMIT 1', (app_id,),
    ).fetchone()
    if not row:
        return None
    review = dict(row)
    review.update(json.loads(review.pop('result')))
    return review


def application_detail(db, app_id):
    row = db.execute(APPLICATION_SELECT + ' WHERE a.id = ?', (app_id,)).fetchone()
    if row is None:
        raise HTTPException(404, 'Candidate application not found.')
    private = db.execute(
        '''SELECT a.notes, a.review_version, a.resume_segments, j.requirements
           FROM applications a JOIN jobs j ON j.id = a.job_id WHERE a.id = ?''', (app_id,),
    ).fetchone()
    history = db.execute(
        '''SELECT h.id, h.from_status, h.to_status, h.created_at, u.email AS actor
           FROM status_history h JOIN hr_users u ON u.id = h.actor_id
           WHERE h.application_id = ? ORDER BY h.id DESC''', (app_id,),
    ).fetchall()
    return {
        **application_response(row), 'notes': private['notes'], 'review_version': private['review_version'],
        'resume_segments': json.loads(private['resume_segments']), 'requirements': json.loads(private['requirements']),
        'history': [dict(event) for event in history], 'ai_review': get_review_record(db, app_id),
    }


def create_app(settings: Settings | None = None, reviewer=gemini_draft):
    settings = settings or Settings.load()

    @asynccontextmanager
    async def lifespan(service):
        init_db(settings.db_path)
        service.state.dummy_password_hash = hash_password('not-an-actual-account-password')
        yield

    api = FastAPI(title='HRMS Portal', version='1.0.0', lifespan=lifespan, docs_url='/api/docs', redoc_url=None, openapi_url='/api/openapi.json')
    api.state.settings = settings
    api.state.login_limit = RateLimit(10, 60)
    api.state.assistant_limit = RateLimit(30, 60)
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost'])
    api.include_router(people_router)
    api.include_router(assistant_router)

    @api.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, error: RequestValidationError):
        # Do not echo invalid inputs such as passwords or resume metadata.
        details = [{key: issue[key] for key in ('loc', 'msg', 'type')} for issue in error.errors()]
        return JSONResponse({'detail': details}, status_code=422)

    @api.middleware('http')
    async def private_responses(request: Request, call_next):
        limits = {'/api/applications': MAX_FILE_BYTES + 64 * 1024, '/api/people/assistant': 8192, '/api/auth/login': 4096}
        limit = limits.get(request.url.path.rstrip('/')) if request.method == 'POST' else None
        length = request.headers.get('content-length')
        if limit and length and length.isascii() and length.isdigit() and (len(length) > 18 or int(length) > limit):
            message = 'The upload exceeds the 8 MB file limit.' if limit > 8192 else 'The request exceeds the size limit.'
            return JSONResponse({'detail': message}, status_code=413, headers=API_HEADERS)
        response = await call_next(request)
        response.headers.update(API_HEADERS)
        return response

    @api.get('/api/health')
    def health():
        return {'status': 'ok'}

    @api.post('/api/auth/login', dependencies=WRITE)
    def login(payload: Login, request: Request, response: Response):
        api.state.login_limit.check(request.client.host if request.client else 'unknown')
        with connect(settings.db_path) as db:
            row = db.execute('''SELECT u.id, u.email, u.password_hash, u.role, u.employee_id, e.name, e.band, e.level
                FROM hr_users u LEFT JOIN employees e ON e.id=u.employee_id
                WHERE u.email=? AND (u.role='hr' OR e.active=1)''', (payload.email.casefold(),)).fetchone()
            stored = row['password_hash'] if row else api.state.dummy_password_hash
            if not verify_password(payload.password, stored) or not row:
                raise HTTPException(401, 'Incorrect email or password.')
            session_token = start_session(db, row['id'], request.cookies.get(SESSION_COOKIE))
        response.set_cookie(SESSION_COOKIE, session_token, max_age=SESSION_SECONDS, httponly=True, secure=settings.cookie_secure, samesite='strict')
        user = {key: row[key] for key in ('id', 'email', 'role', 'employee_id', 'name', 'band', 'level')}
        return {'user': user, 'ai_configured': bool(settings.gemini_api_key)}

    @api.get('/api/auth/session')
    def get_session(user: Account):
        return {'user': user, 'ai_configured': bool(settings.gemini_api_key)}

    @api.post('/api/auth/logout', status_code=204, dependencies=WRITE)
    def logout(request: Request):
        token = request.cookies.get(SESSION_COOKIE)
        if token:
            with connect(settings.db_path) as db:
                db.execute('DELETE FROM sessions WHERE token_hash = ?', (token_hash(token),))
        response = Response(status_code=204)
        response.delete_cookie(SESSION_COOKIE, httponly=True, secure=settings.cookie_secure, samesite='strict')
        return response

    @api.get('/api/jobs')
    def list_jobs(user: User):
        with connect(settings.db_path) as db:
            rows = db.execute('''SELECT j.*, (SELECT COUNT(*) FROM applications a WHERE a.job_id = j.id) AS application_count
                                 FROM jobs j ORDER BY j.id DESC''').fetchall()
        return [job_response(row) for row in rows]

    @api.post('/api/jobs', status_code=201, dependencies=WRITE)
    def create_job(payload: JobInput, user: User):
        with connect(settings.db_path) as db:
            job_id = db.execute('INSERT INTO jobs (title, requirements, created_at) VALUES (?, ?, ?)',
                                (payload.title, json.dumps(payload.requirements), now())).lastrowid
            row = db.execute('SELECT *, 0 AS application_count FROM jobs WHERE id = ?', (job_id,)).fetchone()
        return job_response(row)

    @api.get('/api/applications')
    def list_applications(user: User, job_id: int | None = None, status: Status | None = None):
        filters, params = [], []
        if job_id is not None:
            filters.append('a.job_id = ?')
            params.append(job_id)
        if status is not None:
            filters.append('a.status = ?')
            params.append(status)
        where = ' WHERE ' + ' AND '.join(filters) if filters else ''
        with connect(settings.db_path) as db:
            rows = db.execute(APPLICATION_SELECT + where + ' ORDER BY a.id DESC', params).fetchall()
        return [application_response(row) for row in rows]

    @api.post('/api/applications', status_code=201, dependencies=WRITE)
    def upload_resume(
        user: User,
        job_id: Annotated[int, Form(gt=0)],
        candidate_name: Annotated[str, Form(min_length=1, max_length=120)],
        file: Annotated[UploadFile, File()],
        candidate_email: Annotated[str, Form(max_length=254)] = '',
    ):
        name = candidate_name.strip()
        if not name or not name.isprintable():
            raise HTTPException(422, 'Enter a valid candidate name.')
        with connect(settings.db_path) as db:
            if not db.execute('SELECT 1 FROM jobs WHERE id = ?', (job_id,)).fetchone():
                raise HTTPException(404, 'Job description not found.')
        try:
            email = str(EMAIL.validate_python(candidate_email.strip())) if candidate_email.strip() else ''
        except ValidationError as exc:
            raise HTTPException(422, 'Enter a valid candidate email address.') from exc
        try:
            filename = safe_filename(file.filename or '')
            data = file.file.read(MAX_FILE_BYTES + 1)
            if len(data) > MAX_FILE_BYTES:
                raise HTTPException(413, 'The file exceeds the 8 MB limit.')
            segments = extract_resume(filename, data)
        except ResumeError as exc:
            raise HTTPException(422, str(exc)) from exc
        timestamp = now()
        with connect(settings.db_path) as db:
            candidate_id = db.execute('INSERT INTO candidates (name, email) VALUES (?, ?)', (name, email)).lastrowid
            app_id = db.execute(
                '''INSERT INTO applications (job_id, candidate_id, filename, resume_segments, created_at)
                   VALUES (?, ?, ?, ?, ?)''', (job_id, candidate_id, filename, json.dumps(segments), timestamp),
            ).lastrowid
            db.execute('INSERT INTO status_history (application_id, actor_id, to_status, created_at) VALUES (?, ?, ?, ?)',
                       (app_id, user['id'], 'New', timestamp))
            return application_detail(db, app_id)

    @api.get('/api/applications/{app_id}')
    def get_application(app_id: int, user: User):
        with connect(settings.db_path) as db:
            return application_detail(db, app_id)

    @api.patch('/api/applications/{app_id}', dependencies=WRITE)
    def update_application(app_id: int, payload: ApplicationUpdate, user: User):
        with connect(settings.db_path) as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT status, review_version FROM applications WHERE id = ?', (app_id,)).fetchone()
            if not row:
                raise HTTPException(404, 'Candidate application not found.')
            if row['review_version'] != payload.review_version:
                raise HTTPException(409, 'Another update was saved. Reopen the candidate before saving again.')
            db.execute('UPDATE applications SET status = ?, notes = ?, review_version = review_version + 1 WHERE id = ?',
                       (payload.status, payload.notes.strip(), app_id))
            if row['status'] != payload.status:
                db.execute('''INSERT INTO status_history (application_id, actor_id, from_status, to_status, created_at)
                              VALUES (?, ?, ?, ?, ?)''', (app_id, user['id'], row['status'], payload.status, now()))
            return application_detail(db, app_id)

    @api.post('/api/applications/{app_id}/ai-review', dependencies=WRITE)
    def run_review(app_id: int, user: User):
        if not settings.gemini_api_key:
            raise HTTPException(503, 'Gemini is not configured. Add GEMINI_API_KEY to the backend .env and restart, or continue reviewing manually.')
        with connect(settings.db_path) as db:
            detail = application_detail(db, app_id)
        original = detail['resume_segments']
        sent = minimize_resume(original, detail['candidate_name'], detail['candidate_email'])
        try:
            draft = reviewer(settings, detail['requirements'], sent)
            result = verify_review(draft, detail['requirements'], original, sent)
        except ProviderError as exc:
            raise HTTPException(502, str(exc)) from exc
        with connect(settings.db_path) as db:
            review_id = db.execute(
                'INSERT INTO ai_reviews (application_id, reviewer_id, model, result, created_at) VALUES (?, ?, ?, ?, ?)',
                (app_id, user['id'], settings.gemini_model, json.dumps(result), now()),
            ).lastrowid
            row = db.execute('SELECT model, created_at FROM ai_reviews WHERE id = ?', (review_id,)).fetchone()
        return {'id': review_id, **dict(row), **result}

    return api


app = create_app()
