The implementation should follow a capability-first, incremental build: establish a reliable Obbie core, make hardware detection and feature selection part of setup early, then add memory, intelligence, voice, and proactive behavior as independently testable modules.

I would treat the hardware profiler and capability engine as an early foundation—not as a final installer feature. That way, every later subsystem can use the same capability rules to decide whether it can run, should be restricted, or needs a fallback.

# Obbie implementation plan

## 1. Delivery strategy

Primary objective: deliver a working, text-first Obbie on the 8GB Debian laptop, while keeping the architecture portable to lower-resource Linux systems and ARM devices.

Implementation principles

- Build a working vertical slice before adding optional features.
- Keep deterministic intent handling independent of the LLM.
- Use subprocess interfaces for external engines such as `llama-cli`, Whisper.cpp, and Piper.
- Make voice, semantic routing, and local LLM support optional capabilities.
- Keep user feature preferences separate from what the current machine can support.
- Persist reminders, memory, and important state in SQLite.
- Require explicit permission for actions with system-level effects.
- Define a test and acceptance criterion for every milestone.

## 2. Milestones at a glance

| Milestone | Focus                              | Expected result                                   |
| --------- | ---------------------------------- | ------------------------------------------------- |
| M0        | Project foundation                 | Runnable skeleton and development standards       |
| M1        | Hardware discovery                 | Reliable system profile                           |
| M2        | Capability engine and setup wizard | User-selectable, hardware-aware installation      |
| M3        | Core runtime                       | Working text-first assistant and event system     |
| M4        | Intent and conversation handling   | Reliable command routing and multi-turn context   |
| M5        | Memory and scheduling              | Persistent memory, reminders, and notifications   |
| M6        | Intelligence integrations          | Optional semantic routing and local LLM           |
| M7        | Voice subsystem                    | Optional offline speech input and output          |
| M8        | Proactive behavior                 | Context-aware, persistent proactive notifications |
| M9        | Hardening and release              | Tested installation, recovery, and documentation  |

These are sequential delivery milestones, not fixed calendar estimates. Some can overlap once their interfaces are stable.

## 3. Detailed milestone plan

The order below prioritizes a usable text assistant first. Voice and proactive behavior come later, because they depend on a stable runtime, event model, and persistent state.

# Obbie — Implementation Plan and Milestones

## Project objective

Build a modular, local-first personal assistant for Linux. The first supported configuration is a Debian laptop with 8GB RAM and CPU-only inference. The design should also accommodate lower-memory systems and ARM architectures through hardware-aware feature selection.

The initial release is text-first. Voice, semantic routing, and local LLM inference are optional modules. Home automation is outside the initial scope.

## Milestone 0 — Project foundation

**Purpose:** Establish a consistent project structure, development environment, and module contracts before implementing features.

**Tasks**

- Create the repository and Python package structure.
- Define configuration loading and validation.
- Establish logging, exception handling, and application shutdown behavior.
- Define shared interfaces for services, handlers, and events.
- Add a command-line entry point and version reporting.
- Create a basic test suite and continuous integration workflow.
- Document supported Python and Linux versions.

**Deliverables**

- Runnable Obbie application skeleton.
- `pyproject.toml` or equivalent dependency definition.
- Default configuration file.
- Logging configuration.
- Initial project documentation.
- Unit-test and linting setup.

**Acceptance criteria**

- Obbie starts and exits cleanly.
- Configuration loads and validates.
- Logs are written to the configured location.
- A basic automated test suite passes.
- No optional AI, audio, or network dependency is required to launch the core.

**Exit gate:** A clean installation can launch the empty assistant without optional components.

---

## Milestone 1 — Hardware profiler

**Purpose:** Discover the host system and produce a reliable, machine-readable hardware report.

**Tasks**

- Detect Linux distribution, kernel, Python version, and architecture.
- Detect CPU model, core count, and supported instruction sets where available.
- Detect installed and available RAM, swap, and storage capacity.
- Detect GPU presence without making GPU support mandatory.
- Detect audio input and output devices.
- Check network availability and relevant system permissions.
- Check for required executables and optional dependencies.
- Handle unavailable or restricted system commands gracefully.

**Implementation**

- Prefer Python standard-library modules.
- Use `/proc` and `/sys` on Linux where appropriate.
- Use optional tools such as `lscpu`, `pactl`, `aplay`, and `arecord` only when installed.
- Keep hardware detection separate from feature recommendations.

**Deliverables**

- `setup/hardware_profiler.py`
- Hardware report schema.
- CLI command to display or export the report.
- Mock hardware fixtures for testing.

**Acceptance criteria**

- Correctly identifies x86_64 and ARM architectures when available.
- Reports memory and storage without confusing total capacity with currently available resources.
- Missing optional commands do not crash the profiler.
- Audio devices are reported as present, absent, or unknown.
- Produces valid JSON suitable for later configuration steps.

**Exit gate:** The profiler can generate a complete report even on a minimal Linux installation.

---

## Milestone 2 — Capability engine and setup wizard

**Purpose:** Convert hardware and dependency information into understandable feature choices.

**Tasks**

- Create a feature registry describing each feature's dependencies and resource requirements.
- Define capability states:
  - Supported and recommended
  - Supported with restrictions
  - Missing dependencies
  - Unsupported
  - Disabled by user
- Create build profiles such as Minimal, Standard, and Advanced.
- Generate a recommended configuration from the hardware report.
- Allow the user to override recommendations.
- Validate selections before installation.
- Generate a configuration manifest.
- Keep user-selected features separate from currently available capabilities.

**Suggested initial feature registry**

- Core text assistant
- SQLite memory
- Scheduling and reminders
- Deterministic intent routing
- Semantic intent routing
- Local LLM
- Speech recognition
- Text-to-speech
- External information services
- Proactive notifications
- System monitoring

**Deliverables**

- `setup/feature_registry.py`
- `setup/capability_engine.py`
- `setup/build_profiles.py`
- `setup/dependency_checker.py`
- `setup/configuration_generator.py`
- `setup/setup_wizard.py`
- Generated configuration manifest.

**Acceptance criteria**

- A low-memory system receives a reduced recommendation rather than an impossible default.
- The user can disable optional features.
- The user can select a feature that is currently unavailable and receive a clear explanation of the missing requirement.
- The generated configuration is valid and reproducible.
- Re-running setup does not silently overwrite user preferences.
- Setup works without an internet connection when all selected dependencies are already available.

**Exit gate:** A user can inspect the detected system, choose a build profile, customize features, and generate a valid configuration.

---

## Milestone 3 — Core runtime and event system

**Purpose:** Build the assistant's execution foundation.

**Tasks**

- Implement the application lifecycle.
- Implement an asynchronous event bus.
- Define a standard event envelope and event types.
- Implement handler registration and dispatch.
- Add a command registry.
- Implement a basic terminal interface.
- Add graceful cancellation and shutdown.
- Ensure blocking subprocess operations do not block the main event loop.

**Deliverables**

- `core/engine.py`
- `core/event_bus.py`
- `core/events.py`
- `core/registry.py`
- `core/config.py`
- `ui/cli.py`
- A sample command handler.

**Acceptance criteria**

- Events can be published and consumed by registered handlers.
- Handler failures are logged and do not crash unrelated handlers.
- Shutdown stops background tasks cleanly.
- The terminal interface accepts text and displays responses.
- The core runs without an LLM or audio subsystem.

**Exit gate:** Obbie can receive a text command, route an event, execute a basic handler, and return a response.

---

## Milestone 4 — Intent routing and conversation management

**Purpose:** Make the assistant useful without requiring an LLM.

**Tasks**

- Create a deterministic intent router using registered patterns and handlers.
- Define intent names, required entities, optional entities, and confidence scores.
- Implement entity extraction for common commands.
- Add confidence thresholds and clarification behavior.
- Add a conversation manager for follow-up references and short-term context.
- Distinguish recognized commands from general conversation.
- Add an explicit fallback response when no handler matches.

**Initial intents**

- Help and capability listing
- Time and date
- Calculator
- Create, list, and cancel reminders
- Search or information requests
- Memory lookup
- Application status

**Deliverables**

- `intelligence/intent_router.py`
- `intelligence/entity_extractor.py`
- `core/conversation_manager.py`
- `core/intent_registry.py`
- Initial command handlers.

**Acceptance criteria**

- Known commands route to the correct handler.
- Ambiguous commands trigger clarification rather than unsafe execution.
- Unsupported commands do not produce fabricated success responses.
- Follow-up references work within the active conversation.
- The assistant remains functional when all AI integrations are disabled.

**Exit gate:** A user can complete basic tasks using natural-language text commands and deterministic routing.

---

## Milestone 5 — Persistent memory and scheduling

**Purpose:** Give Obbie durable state and reliable reminders.

**Tasks**

- Create the SQLite database and schema migrations.
- Implement conversation and message persistence.
- Implement structured long-term memories.
- Implement memory search using SQLite FTS5.
- Implement persistent scheduled events.
- Add a scheduler that restores pending events after restart.
- Add notification delivery through the CLI.
- Track completion, cancellation, and missed events.
- Define retention and deletion behavior for stored data.

**Deliverables**

- `memory/database.py`
- `memory/repository.py`
- `memory/memory_manager.py`
- `memory/search.py`
- `scheduler/scheduler.py`
- `scheduler/reminders.py`
- Database migration scripts.

**Acceptance criteria**

- Conversations and selected memories survive restarts.
- A reminder fires at the configured time.
- Pending reminders are restored after a restart.
- Cancelled reminders do not fire.
- Memory search returns relevant stored records.
- Database operations are tested for failure and recovery.

**Exit gate:** Obbie can remember selected information and manage persistent reminders without an external service.

---

## Milestone 6 — Optional intelligence integrations

**Purpose:** Add semantic routing and a local LLM without making either mandatory.

**Tasks**

- Implement semantic intent routing as an optional capability.
- Load the embedding model lazily.
- Benchmark embedding memory and latency on the target system.
- Implement an LLM adapter using the `llama-cli` subprocess.
- Validate structured LLM output before passing it to handlers.
- Enforce timeouts, cancellation, output limits, and error handling.
- Add deterministic fallback when the model is unavailable.
- Add model configuration and capability checks.

**Deliverables**

- `intelligence/semantic_router.py`
- `intelligence/embedding_service.py`
- `llm/llama_adapter.py`
- `llm/model_manager.py`
- Model configuration and integration tests.

**Acceptance criteria**

- Obbie works with the LLM disabled or missing.
- The LLM can be invoked through a subprocess without blocking the core event loop.
- Invalid model output cannot directly execute an action.
- Model failure returns control to deterministic handling.
- Memory and response latency are measured on the target machine.
- Model loading and unloading behavior is documented.

**Exit gate:** Semantic routing and local conversation are optional enhancements, not dependencies of the core assistant.

---

## Milestone 7 — Optional offline voice

**Purpose:** Add speech input and output as independently selectable capabilities.

**Tasks**

- Implement audio device discovery and selection.
- Implement voice activity detection and recording boundaries.
- Integrate Whisper.cpp through a subprocess adapter.
- Integrate Piper through a subprocess or supported local interface.
- Implement speech playback and interruption.
- Add text-only, voice, silent, and hybrid modes.
- Add wake-word support only after basic recording and transcription are stable.
- Handle missing devices, audio failures, and unavailable models.

**Deliverables**

- `voice/audio_manager.py`
- `voice/stt.py`
- `voice/tts.py`
- `voice/vad.py`
- `voice/playback.py`
- Voice-mode configuration.

**Acceptance criteria**

- Text mode works without audio dependencies.
- Voice input produces text that follows the same intent pipeline as typed input.
- Text responses can be spoken when TTS is enabled.
- Audio failures do not terminate the assistant.
- The user can switch to silent mode without restarting Obbie.
- CPU and memory use are measured during speech recognition and playback.

**Exit gate:** Voice is a usable optional interface to the same assistant functionality.

---

## Milestone 8 — Proactive engine and runtime capability management

**Purpose:** Allow Obbie to initiate useful notifications without becoming intrusive.

**Tasks**

- Implement a persistent event observer.
- Define user states such as ACTIVE, IDLE, AWAY, FOCUS, SILENT, and UNKNOWN.
- Implement priority, quiet hours, cooldowns, and notification limits.
- Restore scheduled and pending events after restart.
- Add missed-event handling.
- Implement runtime capability reassessment.
- Track desired features separately from currently available features.
- Degrade gracefully under memory pressure or unavailable dependencies.

**Deliverables**

- `proactive/observer.py`
- `proactive/rules.py`
- `proactive/notification_manager.py`
- `monitoring/capability_manager.py`
- Resource-aware fallback policies.

**Acceptance criteria**

- Notifications respect configured quiet hours and priorities.
- Duplicate notifications are suppressed.
- Missed scheduled events are handled according to policy.
- Temporary resource pressure does not erase user feature preferences.
- Optional features can be suspended or restricted without stopping the core assistant.
- Proactive behavior can be disabled entirely.

**Exit gate:** Proactive behavior is persistent, configurable, and safe to ignore or disable.

---

## Milestone 9 — Hardening, packaging, and release

**Purpose:** Turn the working implementation into an installable and maintainable application.

**Tasks**

- Run the full test suite on the primary Debian target.
- Test reduced-resource configurations and ARM where available.
- Profile startup time, idle memory, peak memory, and command latency.
- Test missing dependencies, interrupted processes, and database recovery.
- Add installation and uninstall scripts.
- Add startup-on-login integration as an optional setup choice.
- Document configuration, feature selection, troubleshooting, and data locations.
- Establish release versioning and migration policy.

**Deliverables**

- Installer and uninstaller.
- Release configuration and dependency manifest.
- User and developer documentation.
- Hardware compatibility test results.
- Release checklist.

**Acceptance criteria**

- A clean installation can complete the setup workflow.
- The selected features match the generated manifest.
- Obbie starts successfully after installation.
- Uninstalling does not unexpectedly delete user data.
- Core functionality passes on the primary target.
- Optional features fail gracefully when unavailable.
- Documented resource measurements match the tested configuration.

**Exit gate:** Obbie is ready for an initial public or personal-use release.

---

## 4. Cross-cutting engineering requirements

These apply throughout implementation rather than being postponed to the final milestone.

### Testing

- Unit tests for each module.
- Integration tests for event routing and subprocess adapters.
- Database migration and restart tests.
- Hardware-profiler tests using mocked system information.
- Capability-engine tests for different RAM, CPU, architecture, and dependency combinations.
- End-to-end tests for common assistant tasks.

### Resource measurement

Record at minimum:

- Idle RAM usage.
- Startup time.
- Peak RAM during each optional subsystem.
- CPU usage during model inference and transcription.
- Response latency for common commands.
- Disk usage for models, indexes, logs, and databases.

Treat resource limits as measured configuration thresholds, not assumptions based only on RAM labels.

### Safety and permissions

- No arbitrary shell execution from user text or model output.
- Use registered handlers for actions.
- Validate all parameters before execution.
- Require confirmation for consequential actions.
- Log action requests and outcomes.
- Keep secrets and private user data out of diagnostic logs.

### Configuration policy

Maintain separate values for:

- `desired_features`: what the user wants enabled.
- `available_features`: what the current system can support.
- `active_features`: what is currently running.
- `restricted_features`: what is temporarily limited.

This distinction is essential for portable installations and runtime resource management.

---

## 5. Recommended initial release scope

The first usable release should not wait for every milestone.

**Obbie 0.1**

- Hardware profiler.
- Capability engine and setup wizard.
- Text CLI.
- Deterministic intent routing.
- Basic command registry.
- SQLite memory.
- Persistent reminders.
- Logging and graceful shutdown.

**Obbie 0.2**

- Conversation context.
- FTS5 memory search.
- Semantic routing.
- Local LLM through `llama-cli`.
- Resource monitoring.

**Obbie 0.3**

- Whisper.cpp and Piper integrations.
- Audio-device handling.
- Silent and voice modes.
- Optional wake-word support.

**Obbie 1.0**

- Proactive observer and notification policies.
- Runtime capability management.
- Installer, documentation, compatibility testing, and release hardening.

A feature should enter a release only when its acceptance criteria pass; a version number should not be used as a substitute for test evidence.

## 6. Suggested development order

1. Create the repository and core contracts.
2. Implement the hardware profiler.
3. Implement the feature registry and capability engine.
4. Build the setup wizard and configuration generator.
5. Implement the text runtime and event bus.
6. Implement deterministic intents and handlers.
7. Add SQLite memory and persistent scheduling.
8. Add semantic routing and the `llama-cli` adapter.
9. Add optional voice.
10. Add proactive behavior and runtime capability management.
11. Run compatibility, resource, and recovery tests.
12. Package and release.

## Definition of success

Obbie should remain a useful text assistant even when every optional AI and voice feature is disabled. Its installer should identify the host's capabilities, recommend a sensible configuration, and let the user make the final feature choices. Optional components should be isolated, resource-aware, and recoverable without compromising the core assistant.

## 4. Milestone dependencies

The critical path is:

\#chatgpt-mermaid-\_r_jq\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI","Helvetica","Apple Color Emoji","Arial",sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_jq\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_jq\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_jq\_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_jq\_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_jq\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_jq\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_jq\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_jq\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_jq\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_jq\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_jq\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_jq\_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_jq\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI","Helvetica","Apple Color Emoji","Arial",sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_jq\_ p{margin:0;}#chatgpt-mermaid-\_r_jq\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI","Helvetica","Apple Color Emoji","Arial",sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_jq\_ .cluster-label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_jq\_ .cluster-label span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_jq\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_jq\_ .label text,#chatgpt-mermaid-\_r_jq\_ span{fill:rgb(237, 237, 237);color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_jq\_ .node rect,#chatgpt-mermaid-\_r_jq\_ .node circle,#chatgpt-mermaid-\_r_jq\_ .node ellipse,#chatgpt-mermaid-\_r_jq\_ .node polygon,#chatgpt-mermaid-\_r_jq\_ .node path{fill:rgb(9, 23, 44);stroke:rgb(31, 78, 148);stroke-width:1px;}#chatgpt-mermaid-\_r_jq\_ .rough-node .label text,#chatgpt-mermaid-\_r_jq\_ .node .label text,#chatgpt-mermaid-\_r_jq\_ .image-shape .label,#chatgpt-mermaid-\_r_jq\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_jq\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_jq\_ .rough-node .label,#chatgpt-mermaid-\_r_jq\_ .node .label,#chatgpt-mermaid-\_r_jq\_ .image-shape .label,#chatgpt-mermaid-\_r_jq\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_jq\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_jq\_ .root .anchor path{fill:rgb(175, 175, 175)!important;stroke-width:0;stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_jq\_ .arrowheadPath{fill:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_jq\_ .edgePath .path{stroke:rgb(175, 175, 175);stroke-width:1px;}#chatgpt-mermaid-\_r_jq\_ .flowchart-link{stroke:rgb(175, 175, 175);fill:none;}#chatgpt-mermaid-\_r_jq\_ .edgeLabel{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-\_r_jq\_ .edgeLabel p{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_jq\_ .edgeLabel rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_jq\_ .labelBkg{background-color:rgba(0, 0, 0, 0.5);}#chatgpt-mermaid-\_r_jq\_ .cluster rect{fill:rgb(48, 48, 48);stroke:rgba(255, 255, 255, 0.15);stroke-width:1px;}#chatgpt-mermaid-\_r_jq\_ .cluster text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_jq\_ .cluster span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_jq\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI","Helvetica","Apple Color Emoji","Arial",sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(48, 48, 48);border:1px solid rgba(255, 255, 255, 0.15);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_jq\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_jq\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_jq\_ .icon-shape,#chatgpt-mermaid-\_r_jq\_ .image-shape{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-\_r_jq\_ .icon-shape p,#chatgpt-mermaid-\_r_jq\_ .image-shape p{background-color:rgb(0, 0, 0);padding:2px;}#chatgpt-mermaid-\_r_jq\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_jq\_ .image-shape .label rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_jq\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_jq\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_jq\_ .node .neo-node{stroke:rgb(31, 78, 148);}#chatgpt-mermaid-\_r_jq\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_jq\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_jq\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_jq\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_jq\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_jq\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_jq\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_jq\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_jq\_ [data-look="neo"].node .neo-line path{stroke:rgb(31, 78, 148);filter:none;}#chatgpt-mermaid-\_r_jq\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_jq\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_jq\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_jq\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_jq\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_jq\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_jq\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_jq\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(153, 206, 255);}#chatgpt-mermaid-\_r_jq\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(153, 206, 255);}#chatgpt-mermaid-\_r_jq\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_jq\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_jq\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-width:1px;}#chatgpt-mermaid-\_r_jq\_ .node rect,#chatgpt-mermaid-\_r_jq\_ .node circle,#chatgpt-mermaid-\_r_jq\_ .node ellipse,#chatgpt-mermaid-\_r_jq\_ .node polygon,#chatgpt-mermaid-\_r_jq\_ .node path{fill:rgb(0, 40, 77);stroke:rgba(255, 255, 255, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_jq\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_jq\_ .mermaid-decision .label-container{fill:rgb(0, 14, 26);stroke:rgb(26, 62, 95);stroke-dasharray:2px,2px;}#chatgpt-mermaid-\_r_jq\_ .edgePaths .flowchart-link{stroke:rgb(175, 175, 175);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_jq\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_jq\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI","Helvetica","Apple Color Emoji","Arial",sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}M0: FoundationM1: Hardware profilerM2: Capability engine andwizardM3: Core runtime and eventbusM4: Intent and conversationM5: Memory and schedulingM6: Semantic routing andlocal LLMM7: VoiceM8: Proactive behaviorM9: Hardening and release

M6, M7, and M8 can be developed in parallel after the core interfaces and persistence layer are stable. I would not start them earlier: doing so risks building integrations around interfaces that later need to change.

## 5. Recommended first development sprint

Keep the first sprint deliberately small. Its goal is to prove that the project can detect its environment and make a valid configuration decision.

1. Create the repository and package structure.
2. Add the configuration schema and logging.
3. Implement CPU, architecture, RAM, storage, OS, and Python detection.
4. Produce a JSON hardware report.
5. Define the initial feature registry.
6. Implement capability states and a small set of profile rules.
7. Write tests using mocked hardware reports.

Sprint completion test: run Obbie's setup command and see a hardware report, a recommended profile, and a list of features with clear availability explanations. No LLM, embeddings, or audio stack should be installed yet.

One important design decision: keep the first release text-first and useful without any model installed. That protects the core project from dependency problems and makes it much easier to validate on smaller machines. The 8GB Debian target can then guide the optional integrations rather than dictate the architecture.&#x20;

Would a weekly Obbie milestone check-in be useful while you work through the implementation?

🛠️Weekly Obbie milestone check-inTap to set up
