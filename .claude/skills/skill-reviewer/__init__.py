"""Skill Review Team - Multi-tier validation framework for skill documentation.

This package contains 6 specialized reviewers organized in 3 tiers:

Tier 1: Correctness (verify skill docs match code reality)
- code_validator: Validates code snippets, imports, file paths
- integration_validator: Validates CLI commands match actual scripts

Tier 2: Completeness (verify all phases documented)
- architecture_reviewer: Verifies workflow phases, error handling, rollback
- dependency_mapper: Maps data flow between skills

Tier 3: Usability (verify first-time user experience)
- documentation_clarity_reviewer: Assesses readability and structure
- end_user_tester: Simulates first-time user experience

Each reviewer produces markdown reports in the reports/ directory.
The orchestrator (scripts/skills/review_team_orchestrator.py) coordinates
all reviewers and produces a master report.
"""

__version__ = "1.0.0"
