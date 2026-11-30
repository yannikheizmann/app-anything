# ADR-0004: Dataclass reflection as the single source

- Status: Accepted
- Date: 2026-11-30
- Deciders: app-anything maintainers

## Context

The manifest format appears in five places if you are not careful: the decoder, the encoder, the JSON schema, the documentation tables and the CLI argument metadata. Hand-maintaining five copies guarantees drift.

## Decision

Frozen dataclasses with field metadata (`doc`, `always`, `cli_positional`) are the only description of the format. One reflection module (`spec/reflect/`) derives decoding, encoding, schemas and documentation from them; the docgen pages render from the same metadata, so a field cannot exist in code without appearing in the docs.

## Consequences

Adding a field is one dataclass line plus metadata; schema, docs and CLI follow automatically. Custom encodings stay possible through the `VALUE_CODECS` registry. The cost is that every contributor must express intent through metadata rather than prose, and the reflection module itself is subtle enough to deserve its own tests.
