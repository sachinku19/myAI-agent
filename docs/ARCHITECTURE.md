# NOVA AI — System Architecture

```mermaid
flowchart LR
    UI["Electron + React UI\n(contextIsolation, sandbox)"] -->|Allowlisted IPC| API["FastAPI Backend\n127.0.0.1:8000"]
    AND["Android Companion\n(Kotlin / Compose / MVVM)"] -->|Bearer Token + WS| API
    API --> MEM["ContextEngine +\nMemoryManager"]
    API --> BRAIN["IntentAnalyzer +\nTaskPlanner + Research/File Assistant"]
    BRAIN --> SEC["PermissionPolicy\n(RiskClassifier, ActionValidator,\nConfirmationManager, AuditLogger)"]
    SEC --> ORCH["PlanExecutor +\nWorkflowEngine (DAG)"]
    ORCH --> TOOLS["ToolRegistry (42 tools)\nWindows / Files / Browser /\nMedia / Communication"]
    API --> DB[("Local MongoDB\nnova_ai")]
    MEM --> DB
    SEC --> DB
    API --> VOICE["Voice Engine\nFaster-Whisper + SAPI TTS"]
```

## Key Layers

- **`apps/desktop/`**: Secure Electron wrapper + React/TypeScript/CSS Modules dashboard.
- **`apps/android/`**: Secure remote controller (all AI reasoning and permissions remain on the Windows backend).
- **`agent-engine/app/brain/`**: Configurable LLM provider (`gemini` or `openai_compatible`), intent analysis, planning, context engine, research & file summarizers.
- **`agent-engine/app/security/`**: Centralized risk classification, action validation, single-use time-limited confirmation tokens, MongoDB audit logging, and device auth.
- **`agent-engine/app/orchestrator/`**: Tool registry, sequential executor, DAG workflow engine, retry/recovery manager, and verification.
- **`agent-engine/app/tools/`**: Modular Windows, file intelligence, document reader, Playwright browser, media, and safe communication handoff services.
- **`agent-engine/app/voice/`**: Lazy-loaded Faster-Whisper STT (non-blocking threadpool) + Windows SAPI TTS.
