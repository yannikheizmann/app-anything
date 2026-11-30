# Events

Generated from `kernel/events.py`; do not edit. Run `app-anything docs` to refresh.

Events are typed, frozen dataclasses emitted into an `EventSink`;
sinks: `ConsoleSink`, `JsonLinesSink`, `CollectingSink`.

| Event | Fields |
|---|---|
| `ArtifactWritten` | path, kind |
| `BackendExited` | code, seconds |
| `BackendFailed` | reason, tail |
| `BackendReady` | url, seconds |
| `BackendSpawned` | argv, pid |
| `HealthPolled` | attempt, status, error |
| `PluginLoadFailed` | entry_point, error |
| `StepFinished` | step, seconds |
| `StepStarted` | step |
| `ToolOutput` | tool, line |
