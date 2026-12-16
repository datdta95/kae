# KAE – TECHNICAL SPECIFICATION & IMPLEMENTATION PLAN

**Project:** Kinetic Animation Engine (KAE)  
**Version:** 0.2 – Core Foundation  
**Status:** Ready for implementation  
**Target OS:** Debian GNU/Linux 13  
**Development Hardware:** Lenovo ThinkPad T580  
**Primary Language:** Python 3  
**3D Backend:** Blender  
**Video Pipeline:** FFmpeg  

---

# 1. PROJECT OVERVIEW

## 1.1. Project Goal

KAE (Kinetic Animation Engine) is a general-purpose, code-driven 3D animation production system. Its first application is educational and entertainment videos for children aged 3–6.

Projects define their own audience, genre, educational goals, visual style and duration where relevant. Core Foundation 0.2 must also accept projects without an age range, characters or dialogue, such as an animation illustrating a mechanical process.

Across the development roadmap, KAE must support the following capabilities.

- Procedural 3D character creation.
- Procedural environment generation.
- Character animation.
- Facial expressions.
- Camera and lighting control.
- Scene and timeline management.
- Dialogue and audio synchronization.
- Vietnamese and English content.
- Automated rendering.
- Video composition and export.

The first children’s series targets episodes of 5–10 minutes.

The long-term goal is to create a reusable animation production engine capable of producing multiple episodes with consistent characters, environments, animation styles and visual identity.

## 1.2. Fundamental Principle: NO AI IN THE PRODUCT

The KAE application must NOT use Artificial Intelligence or Machine Learning.

This restriction applies to the runtime system and all production components.

Strictly prohibited:

- Large Language Models (LLMs).
- Generative AI.
- Machine Learning models.
- Neural TTS.
- AI image generation.
- AI video generation.
- AI-based animation generation.
- AI-based lip-sync.
- AI-based facial animation.
- Cloud AI APIs.
- External AI inference services.
- Pretrained AI models.

The system must rely on conventional software engineering, deterministic algorithms, procedural generation, mathematical models, animation curves, state machines and explicitly authored data.

**Important distinction:** An AI Coding Agent may assist developers in writing and maintaining source code. However, the delivered KAE application must not depend on AI to execute its functions.

Do not add AI-related dependencies or integrations unless the project owner explicitly changes this requirement.

---

# 2. DEVELOPMENT ENVIRONMENT

## 2.1. Current Hardware

Development must initially target this existing machine:

- Laptop: Lenovo ThinkPad T580.
- CPU: Intel Core i5-8350U, 4 cores / 8 threads.
- RAM: 32 GB.
- GPU: NVIDIA GeForce MX150 2 GB.
- Integrated GPU: Intel UHD Graphics 620.
- Storage: 256 GB NVMe SSD.

## 2.2. Operating System

- Debian GNU/Linux 13 (Trixie).
- Python 3.
- Blender.
- FFmpeg.
- Git.

## 2.3. Performance Constraints

The application must be developed with limited hardware resources in mind.

Requirements:

- Do not assume a high-end NVIDIA GPU.
- Do not require CUDA for core functionality.
- Do not require GPU acceleration for core logic.
- Prefer CPU-compatible algorithms.
- Support low-resolution preview rendering.
- Avoid loading unnecessary assets into memory.
- Support short test scenes.
- Do not render full-length episodes during routine development.
- Keep rendering settings configurable.

Initial preview targets:

- Resolution: 640×360 or 1280×720.
- Frame rate: 24 FPS.
- Preview duration: 5–20 seconds.
- Rendering engine: Blender Eevee where supported.

The architecture must allow future migration to a more powerful workstation without requiring changes to the core business logic.

---

# 3. ARCHITECTURE PRINCIPLES

## 3.1. Backend-independent Core

The KAE Core must not depend directly on Blender APIs.

Core modules should operate on application-level data structures.

Blender must be implemented as a rendering and scene execution backend.

The architecture should follow:

    KAE Core
       |
       +-- Project Manager
       +-- Scene Manager
       +-- Character Manager
       +-- Animation Manager
       +-- Timeline Manager
       +-- Camera Manager
       +-- Lighting Manager
       +-- Material Manager
       +-- Audio Manager
       +-- Render Manager
       |
       +-- Backend Interface
                |
                +-- Blender Backend

Future backends may be added without rewriting the core.

## 3.2. Data-driven Design

All project content should be described through structured data.

Prefer JSON for initial project definitions.

Examples:

- Project metadata.
- Character definitions.
- Scene descriptions.
- Animation clips.
- Camera settings.
- Lighting settings.
- Dialogue.
- Timeline events.
- Render configuration.

Avoid hardcoding episode-specific content inside engine modules.

## 3.3. Deterministic Execution

Given identical input data, configuration, software versions and random seeds, the engine should produce equivalent scene and animation results.

Procedural generation must support explicit random seeds.

Avoid uncontrolled randomness.

## 3.4. Modular Design

Each module must:

- Have a clearly defined responsibility.
- Expose a documented public interface.
- Avoid circular dependencies.
- Be independently testable.
- Report errors through the logging system.
- Avoid directly manipulating unrelated modules.

---

# 4. CORE FOUNDATION – VERSION 0.2

The first implementation milestone is Core Foundation.

Do not implement the entire animation production system immediately.

First build a reliable application foundation.

## 4.1. Engine Bootstrap

Responsibilities:

- Initialize application configuration.
- Initialize logging.
- Load registered modules.
- Validate configuration.
- Start the application lifecycle.
- Shut down modules cleanly.

Required interface:

    Engine.initialize()
    Engine.start()
    Engine.shutdown()

The engine must support explicit lifecycle states:

- CREATED
- INITIALIZING
- READY
- RUNNING
- STOPPING
- STOPPED
- ERROR

## 4.2. Configuration Manager

Responsibilities:

- Load configuration files.
- Validate configuration values.
- Support default settings.
- Support project-level overrides.
- Provide read-only configuration access where possible.

Initial configuration file:

    config/engine.json

## 4.3. Logger

Use Python logging.

Requirements:

- Console logging.
- File logging.
- Log levels: DEBUG, INFO, WARNING, ERROR, CRITICAL.
- Timestamped messages.
- Module identification.
- Exception tracebacks.

Log directory:

    logs/

## 4.4. Module Registry

Responsibilities:

- Register modules.
- Resolve module dependencies.
- Initialize modules in dependency order.
- Prevent duplicate registrations.
- Shut down modules in reverse dependency order.

Avoid implementing a complicated plugin framework at this stage.

## 4.5. Event System

Implement a lightweight in-process event bus.

Required operations:

    subscribe(event_name, callback)
    unsubscribe(event_name, callback)
    publish(event_name, payload)

Requirements:

- Synchronous event dispatch initially.
- Safe callback handling.
- Event logging.
- No external message broker.
- No distributed event infrastructure.

## 4.6. Project Manager

Responsibilities:

- Create projects.
- Load projects.
- Validate project structure.
- Save project metadata.
- Resolve project paths.
- Manage project configuration.

A project must have a unique identifier.

## 4.7. Validation System

Use Pydantic or JSON Schema.

Validate:

- Project metadata.
- Engine configuration.
- Scene definitions.
- Character definitions.
- Animation definitions.

Validation errors must be readable and actionable.

---

# 5. TARGET DIRECTORY STRUCTURE

Create the following project structure progressively:

    kae/
    ├── config/
    │   ├── engine.json
    │   └── defaults.json
    │
    ├── projects/
    │   └── demo_episode/
    │       ├── episode.json
    │       ├── scenes/
    │       ├── characters/
    │       ├── dialogue/
    │       └── assets/
    │
    ├── kae/
    │   ├── core/
    │   │   ├── engine.py
    │   │   ├── project.py
    │   │   ├── registry.py
    │   │   ├── events.py
    │   │   ├── config.py
    │   │   └── logger.py
    │   │
    │   ├── scene/
    │   ├── character/
    │   ├── animation/
    │   ├── timeline/
    │   ├── camera/
    │   ├── lighting/
    │   ├── materials/
    │   ├── audio/
    │   ├── dialogue/
    │   ├── assets/
    │   ├── render/
    │   │
    │   ├── backends/
    │   │   └── blender/
    │   │
    │   └── pipeline/
    │
    ├── schemas/
    ├── tests/
    ├── scripts/
    ├── docs/
    ├── outputs/
    ├── logs/
    ├── pyproject.toml
    ├── .gitignore
    └── README.md

Only create modules when they are needed for the current milestone.

Do not generate empty modules for every future feature.

---

# 6. TECHNOLOGY STACK

## Required

- Python 3.
- Python venv.
- Blender Python API.
- FFmpeg.
- Git.
- Pydantic or JSON Schema.
- pytest.
- Ruff.
- SQLite for initial metadata storage.

## Optional

- NumPy for numerical calculations.
- OpenTimelineIO for timeline interchange.
- OpenColorIO for color management.
- Alembic for geometry and animation interchange.
- OpenEXR for high-quality image sequences.

Do not install optional dependencies without a clear implementation requirement.

## Prohibited Dependencies

Do not introduce:

- PyTorch.
- TensorFlow.
- Transformers.
- Diffusers.
- Neural TTS packages.
- AI inference runtimes.
- LLM API clients.
- AI animation SDKs.
- AI video SDKs.

Do not add AI services to requirements files or configuration.

---

# 7. DEVELOPMENT ROADMAP

## Phase 1 – Core Foundation

Estimated period: Months 1–2.

Implement:

1. Engine Bootstrap.
2. Configuration Manager.
3. Logger.
4. Module Registry.
5. Event System.
6. Project Manager.
7. Validation System.
8. Unit tests.

Deliverable:

A working KAE application that can initialize, load a project, validate its configuration, register modules, emit events and shut down cleanly.

No 3D rendering is required for this phase.

## Phase 2 – Scene and Character Foundation

Estimated period: Months 3–4.

Implement:

- Scene data models.
- Object definitions.
- Transform system.
- Material definitions.
- Character DNA.
- Character appearance.
- Procedural primitive generation.
- Character identity validation.

Character DNA must describe:

- Character ID.
- Name.
- Body proportions.
- Colors.
- Eye configuration.
- Facial features.
- Personality metadata.
- Supported expressions.
- Available animation clips.

All character definitions must be deterministic and data-driven.

## Phase 3 – Animation and Blender Backend

Estimated period: Months 5–6.

Implement:

- Animation clips.
- Keyframe interpolation.
- Transform animation.
- Character state machines.
- Camera control.
- Lighting control.
- Blender backend.
- Low-resolution preview rendering.

Animation must use conventional algorithms:

- Linear interpolation.
- Bézier interpolation.
- Easing functions.
- State machines.
- Explicit animation curves.

Do not use AI-generated animation.

## Phase 4 – Dialogue and Audio

Estimated period: Months 7–9.

Implement:

- Dialogue data model.
- Vietnamese dialogue support.
- English dialogue support.
- Audio track management.
- Audio timing.
- Basic phoneme timing.
- Rule-based lip synchronization.

Audio must use explicitly supplied WAV files or conventional non-neural speech synthesis.

Optional conventional TTS candidate:

- eSpeak NG.

KAE must never invoke neural TTS. From 0.14, the owner allows an external agent to prepare a finished WAV using VieNeu outside KAE. Only the audio and authored metadata cross this boundary. No SDK, model, service or inference step belongs to KAE.

Lip-sync must be based on deterministic timing, authored phoneme data or manually configured rules.

## Phase 5 – Production Pipeline

Estimated period: Months 10–12.

Implement:

- Episode Manager.
- Render Queue.
- Render Job model.
- Frame sequence management.
- FFmpeg composition.
- Audio/video synchronization.
- Output validation.
- Episode packaging.
- Production logs.

The first children’s series targets episodes of 5–10 minutes.

Full-length rendering is a later production task and should not be part of normal development testing.

---

# 8. TESTING REQUIREMENTS

Use pytest.

Every core module must have unit tests.

Required test categories:

- Configuration tests.
- Project creation tests.
- Project loading tests.
- Module registration tests.
- Dependency resolution tests.
- Event dispatch tests.
- Validation tests.
- Engine lifecycle tests.
- Error handling tests.

Tests must not require a GPU.

Blender integration tests should be separate from core unit tests.

The default test suite must run on the ThinkPad T580 without rendering a full scene.

---

# 9. RESOURCE MANAGEMENT

The application must be suitable for a laptop with 32 GB RAM and a 2 GB GPU.

Requirements:

- Lazy loading where practical.
- Explicit resource cleanup.
- Avoid unnecessary copies of large data.
- Separate preview and production render profiles.
- Limit concurrent Blender processes.
- Avoid loading full-resolution textures during preview.
- Keep temporary files outside source directories.
- Provide configurable cache locations.

Do not implement a distributed render farm during Core Foundation.

Design interfaces so it can be added later.

---

# 10. SECURITY AND PROJECT QUALITY

Requirements:

- Do not execute arbitrary Python from project JSON.
- Validate file paths.
- Prevent project paths from escaping the project root.
- Handle missing files gracefully.
- Never silently discard validation errors.
- Keep secrets out of source control.
- Pin or document important dependency versions.
- Document installation and execution steps.

All external assets must have explicit provenance and licensing information.

The initial procedural demo must be created using generated geometry and materials, not downloaded character models or premade video assets.

---

# 11. DEFINITION OF DONE – CORE FOUNDATION 0.2

Core Foundation is considered complete only when all conditions below are met:

1. The project installs on Debian 13.
2. A virtual environment can be created successfully.
3. The engine can initialize and shut down.
4. Configuration can be loaded and validated.
5. Logging works in both console and file output.
6. Modules can be registered.
7. Module dependencies are validated.
8. Events can be published and received.
9. A project can be created and loaded.
10. Invalid project data produces readable errors.
11. Automated tests pass.
12. The application runs without a GPU.
13. No AI-related dependency is required.
14. No cloud service is required.
15. Documentation explains how to install, run and test the system.

---

# 12. IMPLEMENTATION INSTRUCTIONS FOR AI CODING AGENT

You are implementing KAE as a conventional software engineering project.

Follow these instructions strictly:

1. Read this specification before writing code.
2. Inspect the existing repository before changing anything.
3. Preserve existing working code unless a change is necessary.
4. Implement only Core Foundation 0.2 initially.
5. Do not implement all future modules prematurely.
6. Use clean Python architecture and type hints.
7. Write tests alongside implementation.
8. Keep modules small and maintainable.
9. Avoid unnecessary abstractions.
10. Do not introduce AI, ML or generative functionality.
11. Do not install unnecessary packages.
12. Do not assume access to high-end GPU hardware.
13. Do not render full-length videos.
14. Provide exact shell commands for installation and execution.
15. Run tests after each meaningful implementation step.
16. Report any failed test honestly.
17. Update README and technical documentation.
18. Explain important architectural decisions.

## Required Implementation Order

Execute in this order:

**Task 1:** Inspect the current repository and environment.

**Task 2:** Create or normalize the project structure.

**Task 3:** Set up Python packaging and development dependencies.

**Task 4:** Implement configuration management.

**Task 5:** Implement logging.

**Task 6:** Implement module registry and dependency resolution.

**Task 7:** Implement event system.

**Task 8:** Implement project manager.

**Task 9:** Implement engine lifecycle.

**Task 10:** Implement validation and automated tests.

**Task 11:** Update documentation.

**Task 12:** Run the complete test suite and provide an implementation report.

Do not proceed to Character Engine or Blender rendering until Core Foundation passes its acceptance criteria.

---

# 13. FINAL PRODUCT VISION

KAE is intended to become a reusable, deterministic and modular 3D animation production engine.

The system must support a range of productions, from children’s stories to technical demonstrations, using the following techniques where applicable.

- Programmatically generated 3D geometry.
- Procedural materials.
- Mathematical animation.
- Deterministic character behavior.
- Explicitly authored dialogue.
- Conventional audio processing.
- Automated rendering and video composition.

**The product must remain fully functional without AI.**

Future AI integration is outside the current scope and must not be assumed or implemented.

**Current priority: Build a reliable, testable and extensible KAE Core Foundation 0.2 on Debian 13.**