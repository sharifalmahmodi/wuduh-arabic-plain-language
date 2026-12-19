"""Wuduh: offline Arabic plain-language release gate."""
from .audit import audit_document, compare_documents
from .model import ReadabilityModel

__version__ = "0.1.0"
__all__ = ["ReadabilityModel", "audit_document", "compare_documents", "__version__"]
