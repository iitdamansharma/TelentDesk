"""Create a synthetic resume for the local assessment demo."""
from pathlib import Path

from docx import Document

from .config import BACKEND


def main():
    target = Path(BACKEND / 'data' / 'sample-resume.docx')
    if target.exists():
        print(f'Sample already exists: {target}')
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    document = Document()
    document.add_heading('Alex Morgan', 0)
    document.add_paragraph('alex@example.com')
    document.add_heading('Sample experience', 1)
    document.add_paragraph('Built Python and FastAPI endpoints for a scheduling service.')
    document.add_paragraph('Wrote automated tests using pytest.')
    document.add_paragraph('Maintained a SQLite database for a small team.')
    document.add_paragraph('This resume is fictional and was generated for the TalentDesk assessment.')
    document.save(target)
    print(f'Created sample resume: {target}')


if __name__ == '__main__':
    main()
