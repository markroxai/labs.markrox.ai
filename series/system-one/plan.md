# System One: Plan

Explore Nimble and other Jev-compatible System One decision models in ETL, code-owned workflows, simulation, and measured evaluation.

Generated from `series.yaml`. Edit that file, then run `python scripts/bootstrap.py`.

Each lab has a **core** scope (~6-8 hours, enough for demo + write-up) and an optional **stretch** scope.

## Phase 0: ETL and Data Quality

### Lab 00: ETL Schema Mapper

_Depends on: None_

**Core**

- [ ] Classify source fields against canonical warehouse columns
- [ ] Detect PII and assess mapping reliability
- [ ] Gate uncertain mappings for human review

**Stretch**

- [ ] Extend the mapper to semantic normalization and data-quality routing

## Phase 1: Workflow Orchestration

### Lab 01: Small-System Workflow Orchestrator

_Depends on: Lab 00_

**Core**

- [ ] Build a code-owned state machine that combines several typed model decisions
- [ ] Route events to deterministic handlers, retries, or human review
- [ ] Record decisions and transitions so a workflow run can be replayed

**Stretch**

- [ ] Compare a decomposed workflow with a single generative-model call

## Phase 2: Simulated Robotics

### Lab 02: Robot Action Gatekeeper (Simulator)

_Depends on: Lab 01_

**Core**

- [ ] Create a small deterministic robot simulator with structured state and legal actions
- [ ] Use Nimble to rank allowed actions, then enforce safety rules in ordinary code
- [ ] Fall back safely when the action is invalid, blocked, or uncertain

**Stretch**

- [ ] Compare text-state decisions with an image-capable decision model

## Phase 3: Model Evaluation

### Lab 03: Decision Model Bake-off

_Depends on: Lab 00_

**Core**

- [ ] Evaluate Nimble and at least one other Jev-compatible model on the same labeled tasks
- [ ] Measure decision quality, probability calibration, review coverage, latency, and memory
- [ ] Validate returned probabilities against held-out labels; do not treat choice confidence as probability of correctness
- [ ] Record hardware and model versions for reproducible comparisons

**Stretch**

- [ ] Compare multimodal models on public or synthetic image and audio tasks
