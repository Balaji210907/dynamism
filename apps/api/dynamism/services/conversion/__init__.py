"""Deterministic file-format conversion (Operation A of the conversion engine).

A source file is extracted with the Phase 03 readers, mapped into the shared
DeliverableContent intermediate representation (headings, paragraphs, tables, slide
groups, sheet groups, provenance metadata) and then written with the operational
deliverable renderers. No model is called for a format conversion.
"""
