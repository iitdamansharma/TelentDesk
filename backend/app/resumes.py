from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZipFile

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

MAX_FILE_BYTES = 8 * 1024 * 1024
MAX_DOCX_EXPANDED_BYTES = 32 * 1024 * 1024
MAX_PDF_PAGES = 40
MAX_TEXT_CHARS = 50_000


class ResumeError(ValueError):
    pass


def safe_filename(filename: str) -> str:
    # Strip both Windows and POSIX path components; never use it as a disk path.
    name = PurePosixPath(filename.replace('\\', '/')).name.strip()
    if not name or len(name) > 180 or not name.isprintable():
        raise ResumeError('Use a readable filename of at most 180 characters.')
    return name


def clean_text(text: str) -> str:
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    return ''.join(c for c in text if c.isprintable() or c in '\n\t').strip()


def extract_resume(filename: str, data: bytes) -> list[dict]:
    suffix = PurePosixPath(filename).suffix.lower()
    if suffix not in {'.pdf', '.docx'}:
        raise ResumeError('Upload a PDF or DOCX file. Legacy DOC is not supported.')
    if not data:
        raise ResumeError('The file is empty.')
    if len(data) > MAX_FILE_BYTES:
        raise ResumeError('The file exceeds the 8 MB limit.')
    try:
        if suffix == '.pdf':
            if b'%PDF-' not in data[:1024]:
                raise ResumeError('The file does not appear to be a PDF.')
            pdf = PdfReader(BytesIO(data))
            if pdf.is_encrypted:
                raise ResumeError('Password-protected PDFs are not supported.')
            if len(pdf.pages) > MAX_PDF_PAGES:
                raise ResumeError('Upload a PDF with at most 40 pages.')
            segments = []
            extracted_size = 0
            for index, page in enumerate(pdf.pages, 1):
                text = clean_text(page.extract_text() or '')
                extracted_size += len(text)
                if extracted_size > MAX_TEXT_CHARS:
                    raise ResumeError('The extracted text exceeds 50,000 characters.')
                if text:
                    segments.append({'page': index, 'text': text})
        else:
            if not data.startswith(b'PK\x03\x04'):
                raise ResumeError('The file does not appear to be a DOCX.')
            with ZipFile(BytesIO(data)) as archive:
                entries = archive.infolist()
                if len(entries) > 2_000 or sum(i.file_size for i in entries) > MAX_DOCX_EXPANDED_BYTES:
                    raise ResumeError('The DOCX expands beyond the allowed size.')
                if 'word/document.xml' not in archive.namelist():
                    raise ResumeError('The file does not contain a DOCX document.')
            doc = Document(BytesIO(data))
            lines = []
            for block in doc.iter_inner_content():
                if isinstance(block, Paragraph):
                    lines.append(block.text)
                elif isinstance(block, Table):
                    for row in block.rows:
                        lines.append(' | '.join(cell.text for cell in row.cells))
            text = clean_text('\n'.join(lines))
            if len(text) > MAX_TEXT_CHARS:
                raise ResumeError('The extracted text exceeds 50,000 characters.')
            segments = [{'page': None, 'text': text}] if text else []
    except ResumeError:
        raise
    except Exception as exc:
        raise ResumeError('The document could not be read. Try exporting it again.') from exc
    if not segments or not any(c.isalnum() for s in segments for c in s['text']):
        raise ResumeError('No selectable resume text was found. Scanned PDFs need OCR before upload.')
    return segments
