"""Wuduh: offline Arabic plain-language release gate."""
from .audit import PolicyContractError, audit_document, compare_documents
from .model import ReadabilityModel

__version__ = "0.3.0"
__all__ = ["PolicyContractError", "ReadabilityModel", "audit_document",
           "compare_documents", "__version__"]
