import json

import httpx
import pytest

from app.config import Settings
from app.reviews import ProviderError, ReviewDraft, gemini_draft, verify_review


def test_gemini_adapter_uses_structured_output_and_header(monkeypatch):
    result = {'summary': 'Built APIs.', 'matches': [{'requirement_id': 1, 'assessment': 'Supported', 'quote': 'Built APIs.'}]}
    settings = Settings(gemini_api_key='synthetic-test-key')
    result_text = json.dumps(result)

    def post(url, *, headers, json: dict, timeout):
        assert url == f'https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent'
        assert headers['x-goog-api-key'] == settings.gemini_api_key
        assert 'synthetic-test-key' not in url and 'synthetic-test-key' not in str(json)
        assert json['generationConfig']['responseMimeType'] == 'application/json'
        assert json['generationConfig']['responseJsonSchema']['type'] == 'object'
        assert json['contents'][0]['role'] == 'user'
        return httpx.Response(200, request=httpx.Request('POST', url), json={'candidates': [{'finishReason': 'STOP', 'content': {'parts': [{'text': 'hidden', 'thought': True}, {'text': result_text}]}}]})

    monkeypatch.setattr('app.reviews.httpx.post', post)
    draft = gemini_draft(settings, ['API development'], [{'page': 1, 'text': 'Built APIs.'}])
    assert draft.model_dump() == result


def test_duplicate_ai_requirement_id_is_rejected():
    row = {'requirement_id': 1, 'assessment': 'Not evidenced', 'quote': ''}
    draft = ReviewDraft.model_validate({'summary': 'An AI draft.', 'matches': [row, row]})
    with pytest.raises(ProviderError, match='exactly once'):
        verify_review(draft, ['Requirement 1', 'Requirement 2'], [], [])


def test_quote_cannot_be_combined_across_pages():
    segments = [{'page': 1, 'text': 'Some example'}, {'page': 2, 'text': 'text appears'}]
    data = {'summary': 'An AI draft.', 'matches': [{'requirement_id': 1, 'assessment': 'Supported', 'quote': 'example text'}]}
    result = verify_review(ReviewDraft.model_validate(data), ['A requirement'], segments, segments)
    match = result['matches'][0]
    assert match['assessment'] == 'Not evidenced' and match['quote'] == '' and match['evidence_warning']
