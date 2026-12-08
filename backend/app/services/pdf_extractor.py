import pymupdf

from app.core.exceptions import DocumentProcessingError
from app.services.dto import PageText


def extract_pages(data: bytes) -> tuple[list[PageText], int]:
    """Extract text per page. CPU-bound: call through ``asyncio.to_thread``.

    Returns (pages_with_text, total_page_count).
    """
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # PyMuPDF raises several unrelated exception types
        raise DocumentProcessingError("The PDF is corrupted or unreadable") from exc

    with document:
        if document.needs_pass:
            raise DocumentProcessingError("Password-protected PDFs are not supported")
        pages = [
            PageText(page_number=page.number + 1, text=text)
            for page in document
            if (text := page.get_text("text", sort=True)).strip()
        ]
        return pages, document.page_count
