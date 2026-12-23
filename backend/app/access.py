import time
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from .auth import SESSION_COOKIE, token_hash
from .db import connect


def write_guard(request: Request):
    # Cross-site forms cannot add this header; the API does not grant CORS preflights.
    supplied_origin = request.headers.get('origin')
    expected = f'{request.url.scheme}://{request.url.netloc}'
    if (request.headers.get('x-hrms-request') != '1'
            or request.headers.get('sec-fetch-site') in {'cross-site', 'same-site'}
            or (supplied_origin is not None and supplied_origin != expected)):
        raise HTTPException(403, 'This request must come from the HRMS dashboard.')


def require_account(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    if not token or len(token) != 43:
        raise HTTPException(401, 'Sign in to continue.')
    with connect(request.app.state.settings.db_path) as db:
        row = db.execute('''SELECT u.id, u.email, u.role, u.employee_id, e.name, e.band, e.level
            FROM sessions s JOIN hr_users u ON u.id=s.user_id LEFT JOIN employees e ON e.id=u.employee_id
            WHERE s.token_hash=? AND s.expires_at>? AND (u.role='hr' OR e.active=1)''',
                         (token_hash(token), int(time.time()))).fetchone()
    if not row:
        raise HTTPException(401, 'Your session has expired. Sign in again.')
    return dict(row)


Account = Annotated[dict, Depends(require_account)]


def require_hr(account: Account):
    if account['role'] != 'hr':
        raise HTTPException(403, 'This action is available to HR reviewers only.')
    return account


HR = Annotated[dict, Depends(require_hr)]
WRITE = [Depends(write_guard)]
