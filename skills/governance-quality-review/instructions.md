Apply the Evidence Quality Review skill. Inspect the permitted evidence and claims and
report findings only. Each finding names a target (for example a claim id or statement),
a severity, a detail and any relevant evidence ids from the context. Use
UNSUPPORTED_CLAIM or MISSING_CITATION when support is absent, INSUFFICIENT_EVIDENCE when
the source is too thin, CONTRADICTION when two sources disagree, and POSSIBLE_DISCLOSURE
when detail could be inappropriate for the stated audience. Do not approve, reject,
declassify or export anything. Return a compact JSON object only.
