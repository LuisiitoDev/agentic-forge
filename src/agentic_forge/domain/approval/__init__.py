"""Approval facts and writer policy."""

from agentic_forge.domain.approval.human_writer import is_authorised
from agentic_forge.domain.approval.writer_facts import WriterFacts

__all__ = ["WriterFacts", "is_authorised"]
