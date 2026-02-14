<!--
Sync Impact Report
- Version change: template-placeholder → 1.0.0
- Modified principles:
	- Placeholder Principle 1 → I. Reliability-First Actuation
	- Placeholder Principle 2 → II. Deterministic Safety Gates
	- Placeholder Principle 3 → III. Explicit Runtime Boundaries
	- Placeholder Principle 4 → IV. Testability via Hardware Abstraction
	- Placeholder Principle 5 → V. Raspberry Pi 5 Performance Budgets
	- Added VI. Privacy-by-Default Telemetry
	- Added VII. Operational Debuggability
- Added sections:
	- Runtime Safety & Performance Constraints
	- Development Workflow & Quality Gates
- Removed sections: None
- Templates requiring updates:
	- ✅ .specify/templates/plan-template.md
	- ✅ .specify/templates/spec-template.md
	- ✅ .specify/templates/tasks-template.md
	- ⚠ pending: .specify/templates/commands/*.md (directory not present)
	- ✅ README.md
- Follow-up TODOs:
	- TODO(COMMAND_TEMPLATES_DIRECTORY): Create .specify/templates/commands if command-specific
		constitution checks are required in this repository.
-->

# RobotArm Runtime Constitution

## Core Principles

### I. Reliability-First Actuation
The runtime MUST default to no motion. The arm MUST NOT move when intent confidence,
speaker attribution, or vision state is uncertain, stale, or contradictory. Any
uncertainty condition MUST fail closed to a safe hold state and emit a diagnostic event.
Rationale: bedside operation requires predictable non-harmful behavior over task
completion.

### II. Deterministic Safety Gates
Every actuation request MUST pass the same ordered safety gates before PWM output:
intent validation, freshness checks, kinematic/joint-limit checks, collision envelope
checks, and rate/jerk limits. Gate ordering and outcomes MUST be deterministic and
replayable from logs. Rationale: deterministic gating enables auditability and prevents
race-dependent behavior.

### III. Explicit Runtime Boundaries
Voice, intent, vision, control, and telemetry modules MUST be isolated behind explicit
interfaces with versioned contracts. Cross-module access to internal state is forbidden;
communication MUST occur through typed events or APIs. Rationale: strict boundaries
reduce coupling and prevent safety regressions from unrelated changes.

### IV. Testability via Hardware Abstraction
Control logic MUST depend on a hardware abstraction layer (HAL) rather than direct device
calls. New behavior MUST include deterministic unit tests with mocks/fakes for the HAL,
plus integration tests for gate sequencing and failure handling. Rationale: most runtime
risk can be validated without physical hardware, accelerating safe iteration.

### V. Raspberry Pi 5 Performance Budgets
Features affecting inference or control MUST declare numeric p95 latency budgets for
camera inference and control-loop cycle time before implementation approval. Pull
requests MUST include measurements demonstrating budgets remain within bounds on a
Raspberry Pi 5 profile (device or representative benchmark harness). Rationale: bounded
latency is required for responsive, safe bedside motion.

### VI. Privacy-by-Default Telemetry
Telemetry MUST exclude raw audio and raw camera frames by default. Raw audio capture or
storage MAY be enabled only through explicit, documented opt-in configuration with clear
retention settings. Logs MUST prefer derived signals, confidence values, and redacted
metadata. Rationale: bedside interactions require minimum-data operation by default.

### VII. Operational Debuggability
All runtime components MUST emit structured logs with a shared request/session ID that is
propagated end-to-end across voice, intent, vision, control, and telemetry. Safety-gate
decisions and actuation outcomes MUST be traceable in a single timeline. Rationale:
operators must diagnose failures quickly without ambiguous multi-module traces.

## Runtime Safety & Performance Constraints

- The runtime MUST provide a single arbitration policy for conflicting goals:
	Safety > Determinism > Reliability > Privacy > Debuggability > Performance >
	Feature Completeness.
- When constraints conflict, implementations MUST choose the simpler, more observable
	behavior over complex autonomy.
- Any new autonomy feature MUST document failure modes, fallback behavior, and operator
	visibility before merge.
- Manual override and emergency-stop paths MUST remain available and validated in test
	scenarios for every release candidate.

## Development Workflow & Quality Gates

- Design artifacts MUST include: uncertainty handling strategy, deterministic gate flow,
	module boundary impact, and latency budget declarations.
- A change cannot be marked ready unless tests cover: fail-closed uncertainty,
	deterministic gate order, HAL-mocked behavior, and structured log/request ID presence.
- Hardware-in-loop validation SHOULD run for release branches; if unavailable, the pull
	request MUST include risk acceptance and simulated evidence for the same cases.
- Code review MUST explicitly record constitution compliance or justified exceptions in
	the implementation plan.

## Governance

This constitution is the highest-priority engineering policy for RobotArm runtime work.
Amendments require: (1) a written proposal, (2) impact analysis on templates and runtime
guidance, and (3) approval by maintainers responsible for safety-critical runtime code.

Versioning policy (semantic):
- MAJOR: incompatible governance changes, principle removals, or redefinition of
	precedence/order.
- MINOR: new principle/section or materially expanded mandatory guidance.
- PATCH: clarifications, wording improvements, and non-semantic refinements.

Compliance review expectations:
- Every plan and pull request MUST include a constitution check outcome.
- Violations MUST be documented with rationale, risk, and mitigation before approval.
- Repository templates MUST stay synchronized with this document after amendments.

**Version**: 1.0.0 | **Ratified**: 2026-02-14 | **Last Amended**: 2026-02-14
