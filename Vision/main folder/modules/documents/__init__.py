"""Document extraction, PDF/DOCX generation, and attachment processing."""

from automation.attachment_tool import (
    ALLOWED_DOCUMENT_EXTENSIONS,
    AttachmentError,
    MAX_UPLOAD_BYTES,
    process_attachment,
)
from automation.file_generator import (
    create_docx_file,
    handle_file_generation_command,
)
from automation.pdf_tool import (
    create_structured_pdf,
    handle_pdf_command,
)

__all__ = [
    "ALLOWED_DOCUMENT_EXTENSIONS",
    "AttachmentError",
    "MAX_UPLOAD_BYTES",
    "create_docx_file",
    "create_structured_pdf",
    "handle_file_generation_command",
    "handle_pdf_command",
    "process_attachment",
]
