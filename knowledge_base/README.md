# Technical knowledge base

Version 6a.1 contains 18 independently reviewable technical notes from nine domains. The prose is original, AI-drafted for HirePilot, and licensed CC BY 4.0. The manifest supplies document attribution and a public reference for verification. External references retain their own licenses. No document has received human review. [Corpus text license](https://creativecommons.org/licenses/by/4.0/)

The loader accepts Markdown and plain text paired with an explicit JSON manifest. Markdown chunks follow headings outside fenced code and display math. Plain text stays whole. Keep sections small enough for the embedding tokenizer. The loader rejects ambiguous heading IDs, duplicate text, oversize sections, malformed metadata, and paths outside the corpus. Keep a source ID and heading stable across revisions when their meaning stays the same. Changes to content or metadata alter the corpus fingerprint. Atomic embedding cache writes reuse unchanged content by SHA-256 across corpus revisions and reject incompatible model revisions or dimensions. The runtime reconstructs exact FAISS cosine search from the vectors.

## Deployment

Retrieval is off by default. Set HIREPILOT_QUESTION_RETRIEVAL to dense-reviewed only after installing the optional CPU dependencies and preparing a deployment-owned corpus. HIREPILOT_KNOWLEDGE_CORPUS can point to a different local corpus directory. HIREPILOT_EMBEDDING_CACHE can point to a local, trusted JSON vector cache outside version control. The optional HIREPILOT_EMBEDDING_MODEL and HIREPILOT_EMBEDDING_REVISION variables select another pinned model. Prepare weights before startup. The backend loads weights locally, with remote code disabled.

Treat the corpus, manifest, and cache as deployment assets. A human review record should identify the reviewer or ticket, the document revision and verified content fingerprint, and the reviewed scope. Any change to reviewed text requires renewed approval. The application checks that review metadata is present. Deployment owners are responsible for authenticating the record and protecting corpus files and caches.

Reviewed passages inform question premises and potential rubric concepts. The existing experimental rubric catalog still governs whether a question has an approved scoring scope. Proposed concepts and generated questions require separate review before catalog promotion. The default scorer and existing reports retain their original scoring behavior.

## Relevance review

Present each development query with shuffled candidate passages stripped of rank, retrieval score, embedding model, and provisional judgment. Ask two reviewers to judge independently using 0 for irrelevant, 1 for partially applicable, and 2 for directly supporting the information need. Include an explicit insufficient-evidence decision and a short justification. Resolve discrepancies with an adjudicator who records a rationale and preserves each independent judgment. Save reviewed labels in a new artifact keyed by query ID, chunk ID, and corpus fingerprint. Keep provisional labels and reviewed labels separately versioned. Future held-out retrieval judgments require separate fixtures and selection procedures.
