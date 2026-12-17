# Runtime architecture

```mermaid
flowchart TD
  UI[React dashboard] --> API[Local FastAPI]
  API --> DB[(SQLite WAL)]
  API --> C[Channel, audit and strategy services]
  C --> Y[YouTube Data and Analytics]
  C --> CSV[Studio CSV]
  C --> DB
  API --> P[Production]
  S[APScheduler] --> J[SQLite queue and worker]
  J --> P
  P --> L[Ollama or templates]
  P --> T[Edge TTS, SAPI or manual voice]
  P --> F[Local FFmpeg and Pillow]
  F --> QA[Technical QA and checksum]
  QA --> G[Owner approval and channel check]
  G --> U[YouTube upload]
```

Run a single worker process. Locks serialize local model calls, scene encodes and final muxing within that process. File generation, database writes and external uploads are separate operations. Recovery can repeat incomplete stages. The schema uses versioned initialization in backend/app/migrations/runner.py. The Windows credential vault protects a Fernet key with DPAPI. Project media lives outside SQLite.
