"""Local retrieval-augmented generation support: chunking, embeddings, hybrid search.

Three scopes are separated: source chunks (one task), project chunks (all tasks in an
authorised project), and product-knowledge chunks (DYNAMISM documentation). Retrieval is
permission-filtered by the caller's project scope; chunks never cross projects.
"""
