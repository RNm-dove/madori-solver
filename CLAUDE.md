# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

A Python-based floor plan (間取り) optimizer that uses Google OR-Tools to solve building placement problems under Japanese architectural regulations.

## Setup

```bash
pip install -r requirements.txt  # installs ortools
```

## Running

```bash
python madori_solver.py   # main CP-SAT solver for building layout optimization
python sample_solver.py   # simple LP example using GLOP solver
```

## Architecture

The project uses two different OR-Tools solvers:

- **`madori_solver.py`** — Uses `cp_model.CpModel` (CP-SAT, constraint programming). Models building placement on a discretized grid (0.1m units via `scale = 10`). Enforces Japanese building regulations as hard constraints:
  - 建蔽率 (building coverage ratio, max 60%)
  - 容積率 (floor area ratio, max 150%)
  - 高さ規制 (height restriction)
  - Site boundary constraints
  - 希望床面積坪数 (minimum desired floor area in tsubo)
  - Objective: maximize building width

- **`sample_solver.py`** — Uses `pywraplp.Solver` (GLOP, linear programming). A basic LP example for reference.

## Workflow Convention

After every task or subtask: summarize what was done, what happened, and what comes next — then read it aloud with `say`:

```bash
~/.local/bin/say "summary text here"
```

`say` is a WSL2 wrapper that speaks via Windows TTS (PowerShell `System.Speech`). It lives at `~/.local/bin/say`.

## Key Modeling Details

- Grid is `20m × 20m` (site), discretized at 0.1m (`scale = 10`)
- All dimensions are stored as integers in 0.1m units; divide by `scale` (or `scale²` for areas) when printing results
- `AddMultiplicationEquality` is used for nonlinear products (area = width × depth), which requires CP-SAT rather than LP
