"""Owner-scoped, bounded policy chat. Never persist or forward the conversation transcript."""
import json
import time
from math import ceil
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from .access import Account, WRITE
from .assistant_policy import CARDS, identify, render, verified_intent
from .db import connect

router = APIRouter(prefix='/api/people/assistant', tags=['HR policy assistant'])
WINDOW_BUDGET = 2048
COMPACT_PERCENT = 70
THREAD_TTL = 12 * 60 * 60
MAX_THREADS = 20
SUMMARY_SIZE = 4


class AssistantInput(BaseModel):
    level: Literal['Employee', 'Manager', 'VP', 'HR', 'Labor category']
    band: Literal['B1', 'B2', 'B3', 'B4', 'B5']
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]
    thread_id: UUID | None = None
    use_gemini: bool = False


def unit_count(text):
    return ceil(len(text.encode('utf-8', errors='replace')) / 3)


def advance_window(estimate, seen, question, answer):
    exchange_cost = 16 + unit_count(question) + unit_count(answer)
    compacted = (estimate + exchange_cost) * 100 > WINDOW_BUDGET * COMPACT_PERCENT
    if not compacted:
        return estimate + exchange_cost, False, []
    labels = [CARDS[key].title for key in seen]
    summary_cost = 16 + unit_count('Earlier policy topics: ' + ', '.join(labels))
    return summary_cost + exchange_cost, True, labels


def decode_topics(raw):
    return tuple(key for key in json.loads(raw) if key in CARDS)


def db_for(request):
    return connect(request.app.state.settings.db_path)


def thread_save(db, account_id, thread_id, previous, payload, topics, seen, estimate, compact_count):
    current = int(time.time())
    expires = current + THREAD_TTL
    data = (json.dumps(topics), json.dumps(seen), estimate, compact_count, expires)
    if previous is not None:
        updated = db.execute('''UPDATE assistant_threads
            SET last_topics=?, summary_topics=?, estimate=?, compact_count=?, expires_at=?, version=version+1
            WHERE id=? AND account_id=? AND version=? AND expires_at>?''',
                             (*data, thread_id, account_id, previous['version'], current)).rowcount
        if not updated:
            raise HTTPException(409, 'This chat changed or expired. Start a new chat if the problem persists.')
        return
    db.execute('DELETE FROM assistant_threads WHERE expires_at<=?', (current,))
    db.execute('''DELETE FROM assistant_threads WHERE id IN (
        SELECT id FROM assistant_threads WHERE account_id=? ORDER BY expires_at DESC,id DESC LIMIT -1 OFFSET ?)''',
               (account_id, MAX_THREADS - 1))
    db.execute('''INSERT INTO assistant_threads
        (id, account_id,level,band,last_topics,summary_topics,estimate,compact_count,expires_at,version)
        VALUES (?,?,?,?,?,?,?,?,?,0)''', (thread_id, account_id, payload.level, payload.band, *data))


@router.post('', dependencies=WRITE)
def ask(request: Request, payload: AssistantInput, account: Account):
    request.app.state.assistant_limit.check(str(account['id']))
    previous = None
    thread_id = str(payload.thread_id or uuid4())
    if payload.thread_id:
        with db_for(request) as db:
            previous = db.execute('SELECT * FROM assistant_threads WHERE id=? AND account_id=? AND expires_at>?',
                                  (thread_id, account['id'], int(time.time()))).fetchone()
        if previous is None:
            raise HTTPException(404, 'Chat is unavailable. Start a new chat.')
        if (previous['level'], previous['band']) != (payload.level, payload.band):
            raise HTTPException(409, 'Start a new chat to change your policy profile.')
    last = decode_topics(previous['last_topics']) if previous else ()
    seen = decode_topics(previous['summary_topics']) if previous else ()
    outcome, topics = identify(payload.question, last)
    answer, sources = render(outcome, topics)
    mode = 'Local policy demo'
    # Only cross-check a single explicit, locally grounded intent. Never give
    # Gemini the history, role, staff data, or policy records.
    if payload.use_gemini and len(topics) == 1 and identify(payload.question) == ('answered', topics):
        if verified_intent(request.app.state.settings, payload.question, topics[0]):
            mode = 'Gemini-checked intent'
    estimate, compacted, summary = advance_window(previous['estimate'] if previous else 0, seen, payload.question, answer)
    count = (previous['compact_count'] if previous else 0) + int(compacted)
    current_seen = tuple(dict.fromkeys(key for key in reversed((*seen, *topics))))[:SUMMARY_SIZE][::-1]
    with db_for(request) as db:
        db.execute('BEGIN IMMEDIATE')
        thread_save(db, account['id'], thread_id, previous, payload, topics or last, current_seen, estimate, count)
    return {
        'thread_id': thread_id, 'level': payload.level, 'band': payload.band, 'mode': mode, 'outcome': outcome,
        'answer': answer, 'sources': sources,
        'memory': {'estimated_percent': round(100 * estimate / WINDOW_BUDGET, 1), 'threshold_percent': COMPACT_PERCENT,
                   'compacted': compacted, 'compactions': count, 'summary_topics': summary},
    }


@router.delete('/{thread_id}', status_code=204, dependencies=WRITE)
def clear(request: Request, thread_id: UUID, account: Account):
    with db_for(request) as db:
        db.execute('DELETE FROM assistant_threads WHERE id=? AND account_id=?', (str(thread_id), account['id']))
