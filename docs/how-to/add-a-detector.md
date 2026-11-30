# Add a detector

Detectors run only inside `init`: they look at project files and propose
manifest fragments. The working examples are
[`src/app_anything/project/detect/backend.py`](../../src/app_anything/project/detect/backend.py)
(the Flask, FastAPI, Express and plain-HTTP detectors) and
[`frontend.py`](../../src/app_anything/project/detect/frontend.py) (static,
Vite, Next, CRA), with contract tests in `tests/contract/test_builtins.py`.

## 1. One trigger, one proposal

```python
@detector("deno", Facet.BACKEND)
class DenoDetector:
    def detect(self, root: Path) -> Proposal | None:
        if not _imports_deno(root):
            return None
        return Proposal(
            DetectorMeta("deno", Facet.BACKEND),
            {
                "backend": {
                    "runtime": "deno>=2",
                    "entry": "deno task start",
                    "sources": ["main.ts"],
                    "lock": "deno.lock",
                    "health": "/healthz",
                }
            },
        )
```

Rules of thumb from the builtin detectors:

- Return `None` on any doubt — detection only proposes, the developer
  confirms, and the compiler never guesses (ADR-0012).
- Propose only what the files justify; `package.json` dependencies name
  the framework, the entry script names the command.
- A backend proposal must include `requires: ["backend.process"]` and
  `served_by: "backend"` when the backend serves the frontend.

## 2. Register and test

`init` collects every detector automatically once the module is listed in
`builtin_contributions()`. Subclass `DetectorContract`
(`app_anything.sdk.testing`) with a `positive_root` that triggers yours and
let the suite assert the proposal shape — including that an empty root
yields `None`.

## 3. Keep the example honest

Point your detector at a real-world shape and add it to
`examples/` if it is a new stack: the suite runs `init` over every example,
so a detector that only works on synthetic files will be caught.
