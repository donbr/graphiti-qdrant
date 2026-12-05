---
name: docs-first-run-guide-generator
description: "Generate consolidated first-run documentation from scattered sources. Use when you need to create FIRST_RUN_GUIDE.md, generate skill integration guides, or produce end-to-end walkthrough documentation. Trigger on 'generate first run guide', 'create documentation', 'consolidate docs', or 'generate walkthrough'."
---

# Documentation First Run Guide Generator

Automatically generate comprehensive first-run guides by extracting, consolidating, and validating content from multiple documentation sources (CLAUDE.md, README.md, ARCHITECTURE.md, skill review reports).

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                  DOCUMENTATION GENERATION PIPELINE                       │
├─────────────────────────────────────────────────────────────────────────┤
│  PHASE 1: Content Extraction                                            │
│  ├── Parse CLAUDE.md (Environment, Commands, Pipeline)                  │
│  ├── Parse README.md (Quick Start, Prerequisites)                       │
│  ├── Parse ARCHITECTURE.md (System diagrams, components)                │
│  ├── Parse SKILL_REVIEW_MASTER_REPORT.md (Critical findings)            │
│  └── Extract skills metadata from .claude/skills/*/SKILL.md             │
├─────────────────────────────────────────────────────────────────────────┤
│  PHASE 2: Template Population                                           │
│  ├── Fill first_run_guide_template.md with extracted content            │
│  ├── Order sections: Prerequisites → Setup → Pipeline → MCP → Test      │
│  ├── Generate skill integration workflows                               │
│  └── Add cross-references to authoritative sources                      │
├─────────────────────────────────────────────────────────────────────────┤
│  PHASE 3: Validation                                                    │
│  ├── Verify all bash commands are executable                            │
│  ├── Check file paths exist in repository                               │
│  ├── Validate no contradictions between sections                        │
│  └── Ensure critical review findings addressed                          │
├─────────────────────────────────────────────────────────────────────────┤
│  PHASE 4: Output Generation                                             │
│  ├── Write docs/FIRST_RUN_GUIDE.md                                      │
│  ├── Write docs/SKILL_INTEGRATION_GUIDE.md                              │
│  ├── Update README.md with links                                        │
│  └── Update CLAUDE.md Related Documentation section                     │
└─────────────────────────────────────────────────────────────────────────┘
```

## Workflow: 4-Phase Generation

### Phase 1: Content Extraction

Extract relevant sections from multiple documentation sources.

```python
from pathlib import Path
import re
from typing import Dict, List

def extract_from_claude_md(repo_root: Path) -> Dict[str, str]:
    """Extract key sections from CLAUDE.md."""
    claude_md_path = repo_root / "CLAUDE.md"
    content = claude_md_path.read_text()

    sections = {}

    # Extract Environment Setup section
    env_match = re.search(
        r'## Environment Setup\n(.*?)(?=\n## |\Z)',
        content,
        re.DOTALL
    )
    if env_match:
        sections['environment_setup'] = env_match.group(1).strip()

    # Extract Common Commands section
    commands_match = re.search(
        r'## Common Commands\n(.*?)(?=\n## |\Z)',
        content,
        re.DOTALL
    )
    if commands_match:
        sections['common_commands'] = commands_match.group(1).strip()

    # Extract Pipeline Architecture
    arch_match = re.search(
        r'### Processing Pipeline\n(.*?)(?=\n### |\n## |\Z)',
        content,
        re.DOTALL
    )
    if arch_match:
        sections['pipeline_architecture'] = arch_match.group(1).strip()

    return sections

def extract_from_readme(repo_root: Path) -> Dict[str, str]:
    """Extract Quick Start and Prerequisites from README.md."""
    readme_path = repo_root / "README.md"
    content = readme_path.read_text()

    sections = {}

    # Extract Prerequisites
    prereq_match = re.search(
        r'## Prerequisites\n(.*?)(?=\n## |\Z)',
        content,
        re.DOTALL
    )
    if prereq_match:
        sections['prerequisites'] = prereq_match.group(1).strip()

    # Extract Quick Start
    quick_start_match = re.search(
        r'## Quick Start\n(.*?)(?=\n## |\Z)',
        content,
        re.DOTALL
    )
    if quick_start_match:
        sections['quick_start'] = quick_start_match.group(1).strip()

    return sections

def extract_skills_metadata(repo_root: Path) -> List[Dict[str, str]]:
    """Extract metadata from all skill SKILL.md files."""
    skills_dir = repo_root / ".claude" / "skills"
    skills = []

    for skill_dir in skills_dir.iterdir():
        if not skill_dir.is_dir():
            continue

        skill_md = skill_dir / "SKILL.md"
        if not skill_md.exists():
            continue

        content = skill_md.read_text()

        # Extract frontmatter
        frontmatter_match = re.search(
            r'^---\n(.*?)\n---',
            content,
            re.DOTALL
        )

        if frontmatter_match:
            frontmatter = frontmatter_match.group(1)
            name_match = re.search(r'name:\s*(.+)', frontmatter)
            desc_match = re.search(r'description:\s*"(.+)"', frontmatter)

            skills.append({
                'name': name_match.group(1).strip() if name_match else skill_dir.name,
                'description': desc_match.group(1).strip() if desc_match else '',
                'file_path': str(skill_md.relative_to(repo_root))
            })

    return skills

def extract_review_findings(repo_root: Path) -> Dict[str, any]:
    """Extract critical findings from skill review report."""
    report_path = repo_root / "reports" / "SKILL_REVIEW_MASTER_REPORT.md"

    if not report_path.exists():
        return {
            'critical_count': 0,
            'warning_count': 0,
            'info_count': 0,
            'findings': []
        }

    content = report_path.read_text()

    # Extract counts
    critical_match = re.search(r'Total Critical Issues:\*\* (\d+)', content)
    warning_match = re.search(r'Total Warnings:\*\* (\d+)', content)
    info_match = re.search(r'Total Info Items:\*\* (\d+)', content)

    return {
        'critical_count': int(critical_match.group(1)) if critical_match else 0,
        'warning_count': int(warning_match.group(1)) if warning_match else 0,
        'info_count': int(info_match.group(1)) if info_match else 0,
        'report_path': 'reports/SKILL_REVIEW_MASTER_REPORT.md'
    }
```

### Phase 2: Template Population

Fill template sections with extracted content.

```python
def populate_first_run_guide_template(
    template_path: Path,
    extracted_content: Dict[str, any]
) -> str:
    """Populate template with extracted content."""
    template = template_path.read_text()

    # Replace placeholders
    populated = template.replace(
        '{{PREREQUISITES}}',
        extracted_content.get('prerequisites', 'See README.md for prerequisites.')
    )

    populated = populated.replace(
        '{{ENVIRONMENT_SETUP}}',
        extracted_content.get('environment_setup', '')
    )

    populated = populated.replace(
        '{{PIPELINE_COMMANDS}}',
        extracted_content.get('common_commands', '')
    )

    # Add skill references
    skills_list = '\n'.join([
        f"- **{s['name']}**: {s['description']}"
        for s in extracted_content.get('skills', [])
    ])
    populated = populated.replace('{{AVAILABLE_SKILLS}}', skills_list)

    # Add review findings summary
    review = extracted_content.get('review_findings', {})
    review_summary = f"""
**Skill Review Status:**
- Critical Issues: {review.get('critical_count', 0)}
- Warnings: {review.get('warning_count', 0)}
- Info Items: {review.get('info_count', 0)}

See [{review.get('report_path', 'reports/SKILL_REVIEW_MASTER_REPORT.md')}]({review.get('report_path', '')}) for details.
"""
    populated = populated.replace('{{REVIEW_SUMMARY}}', review_summary)

    return populated

def generate_skill_integration_guide(
    skills_metadata: List[Dict[str, str]],
    repo_root: Path
) -> str:
    """Generate skill integration guide showing workflow."""

    # Filter pipeline skills
    pipeline_skills = [
        s for s in skills_metadata
        if s['name'].startswith('docs-') and s['name'] != 'docs-first-run-guide-generator'
    ]

    # Sort by execution order
    skill_order = [
        'docs-change-detector',
        'docs-incremental-processor',
        'docs-qdrant-sync',
        'docs-pipeline-orchestrator'
    ]
    pipeline_skills = sorted(
        pipeline_skills,
        key=lambda s: skill_order.index(s['name']) if s['name'] in skill_order else 999
    )

    guide = """# Skill Integration Guide

This guide explains how the incremental documentation pipeline skills work together.

## Pipeline Skills Overview

The incremental pipeline consists of 3 processing agents coordinated by 1 orchestrator:

"""

    for i, skill in enumerate(pipeline_skills, 1):
        agent_type = "Orchestrator" if "orchestrator" in skill['name'] else f"Agent {i}"
        guide += f"""
### {agent_type}: {skill['name']}

**Description:** {skill['description']}

**Documentation:** [`{skill['file_path']}`]({skill['file_path']})

"""

    guide += """
## 3-Agent Workflow

```mermaid
graph LR
    A[docs-change-detector] --> B[docs-incremental-processor]
    B --> C[docs-qdrant-sync]
    D[docs-pipeline-orchestrator] -.coordinates.-> A
    D -.coordinates.-> B
    D -.coordinates.-> C
```

### Data Flow

1. **Agent 1 Output:** `data/interim/delta/changed_sources.json`
   - Lists sources with HTTP header or content hash changes
   - Input for Agent 2

2. **Agent 2 Output:** `data/interim/delta/delta_pages.json`
   - Page-level deltas (new, updated, deleted)
   - Includes SHA-256 hashes and semantic deduplication results
   - Input for Agent 3

3. **Agent 3 Output:** `data/interim/delta/sync_report.json`
   - Qdrant sync results (upserted/deleted point counts)
   - Pre/post-sync snapshot names for rollback
   - Final pipeline state

### State Tracking

**Pipeline State Files:**
- `data/pipeline_state/last_successful_run.json` - Latest run metadata + cost analysis
- `data/pipeline_state/audit_trail.jsonl` - Append-only event log

**Rollback Support:**
- Pre-sync snapshots: `data/processed/snapshots/{collection}_{timestamp}_pre.json`
- Post-sync snapshots: `data/processed/snapshots/{collection}_{timestamp}_post.json`

## Manual Skill Invocation

### Run Individual Agents

```bash
# Agent 1: Detect changes
uv run python scripts/download_llms_raw.py --check-only

# Agent 2: Process deltas
uv run python scripts/split_llms_pages.py --changed-only --with-deltas

# Agent 3: Sync to Qdrant
uv run python scripts/sync_to_qdrant.py --delta-manifest data/interim/delta/delta_pages.json
```

### Run Full Orchestrated Pipeline

```bash
# Incremental mode (default)
uv run python scripts/run_pipeline.py

# Full mode (re-process everything)
uv run python scripts/run_pipeline.py --mode full

# Dry-run (check environment)
uv run python scripts/run_pipeline.py --dry-run
```

## Error Handling

**Agent 1 Failure:**
- Safe to retry (read-only operations)
- No Qdrant state modified

**Agent 2 Failure:**
- Delta manifest incomplete
- DO NOT run Agent 3 until fixed
- Check `data/interim/delta/delta_pages.json` for errors

**Agent 3 Failure:**
- Pre-sync snapshot created before any changes
- Rollback using: `uv run python scripts/sync_to_qdrant.py --rollback <snapshot_name>`
- Check `data/interim/delta/sync_report.json` for snapshot name

## See Also

- [CLAUDE.md](../CLAUDE.md) - Full project documentation
- [INCREMENTAL_PIPELINE_VALIDATION.md](INCREMENTAL_PIPELINE_VALIDATION.md) - Pipeline validation guide
- [ARCHITECTURE.md](ARCHITECTURE.md) - System architecture details
"""

    return guide
```

### Phase 3: Validation

Validate generated content for correctness.

```python
import subprocess
from pathlib import Path

def validate_bash_commands(content: str, repo_root: Path) -> List[Dict[str, str]]:
    """Validate bash commands in markdown code blocks."""
    issues = []

    # Extract bash code blocks
    bash_blocks = re.findall(
        r'```bash\n(.*?)\n```',
        content,
        re.DOTALL
    )

    for i, block in enumerate(bash_blocks, 1):
        for line in block.split('\n'):
            line = line.strip()
            if not line or line.startswith('#'):
                continue

            # Check if command exists (first token)
            command = line.split()[0]
            try:
                subprocess.run(
                    ['which', command],
                    capture_output=True,
                    check=True,
                    cwd=repo_root
                )
            except subprocess.CalledProcessError:
                issues.append({
                    'type': 'command_not_found',
                    'block': i,
                    'command': command,
                    'line': line
                })

    return issues

def validate_file_paths(content: str, repo_root: Path) -> List[Dict[str, str]]:
    """Validate file paths mentioned in content."""
    issues = []

    # Find markdown links to files
    file_links = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', content)

    for link_text, path in file_links:
        if path.startswith('http'):
            continue

        full_path = repo_root / path.lstrip('./')
        if not full_path.exists():
            issues.append({
                'type': 'file_not_found',
                'path': path,
                'link_text': link_text
            })

    return issues

def validate_no_contradictions(
    first_run_content: str,
    claude_md_content: str
) -> List[Dict[str, str]]:
    """Check for contradictions between generated guide and CLAUDE.md."""
    issues = []

    # Check environment variables consistency
    first_run_env_vars = set(re.findall(r'`([A-Z_]+)`', first_run_content))
    claude_env_vars = set(re.findall(r'`([A-Z_]+)`', claude_md_content))

    missing_in_first_run = claude_env_vars - first_run_env_vars
    if missing_in_first_run:
        issues.append({
            'type': 'missing_env_vars',
            'details': f"Missing in FIRST_RUN_GUIDE: {missing_in_first_run}"
        })

    return issues

def validate_critical_findings_addressed(
    content: str,
    review_findings: Dict[str, any]
) -> List[Dict[str, str]]:
    """Ensure documentation addresses critical review findings."""
    issues = []

    if review_findings.get('critical_count', 0) > 0:
        # Check if guide mentions review report
        if 'SKILL_REVIEW_MASTER_REPORT' not in content:
            issues.append({
                'type': 'review_not_referenced',
                'details': 'Critical issues exist but not mentioned in guide'
            })

    return issues
```

### Phase 4: Output Generation

Write generated documentation files.

```python
def write_first_run_guide(content: str, repo_root: Path) -> Path:
    """Write FIRST_RUN_GUIDE.md."""
    output_path = repo_root / "docs" / "FIRST_RUN_GUIDE.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content)
    return output_path

def write_skill_integration_guide(content: str, repo_root: Path) -> Path:
    """Write SKILL_INTEGRATION_GUIDE.md."""
    output_path = repo_root / "docs" / "SKILL_INTEGRATION_GUIDE.md"
    output_path.write_text(content)
    return output_path

def update_readme(repo_root: Path) -> None:
    """Update README.md with link to FIRST_RUN_GUIDE.md."""
    readme_path = repo_root / "README.md"
    content = readme_path.read_text()

    # Add callout at top of Quick Start section
    callout = """
> **New to graphiti-qdrant?** Start with [FIRST_RUN_GUIDE.md](docs/FIRST_RUN_GUIDE.md) for a complete walkthrough from zero to working MCP server.

"""

    if callout.strip() not in content:
        # Insert after ## Quick Start header
        content = re.sub(
            r'(## Quick Start\n)',
            r'\1' + callout,
            content
        )
        readme_path.write_text(content)

def update_claude_md(repo_root: Path) -> None:
    """Update CLAUDE.md Related Documentation section."""
    claude_md_path = repo_root / "CLAUDE.md"
    content = claude_md_path.read_text()

    # Find Related Documentation section
    related_docs_match = re.search(
        r'## Related Documentation\n',
        content
    )

    if related_docs_match:
        # Add new links at top of section
        new_links = """- **[FIRST_RUN_GUIDE.md](docs/FIRST_RUN_GUIDE.md)** - Complete walkthrough from zero to working MCP server
- **[SKILL_INTEGRATION_GUIDE.md](docs/SKILL_INTEGRATION_GUIDE.md)** - How incremental pipeline skills work together
"""

        insert_pos = related_docs_match.end()
        content = content[:insert_pos] + new_links + content[insert_pos:]
        claude_md_path.write_text(content)
```

## Output Format

**Generated Files:**

1. `docs/FIRST_RUN_GUIDE.md` (~1500 lines)
   - Sections: Prerequisites, Environment Setup, Choose Pipeline, Run Pipeline, Choose MCP Server, Configure Claude Code, Test, Troubleshooting

2. `docs/SKILL_INTEGRATION_GUIDE.md` (~500 lines)
   - 3-agent workflow, data flow, manual invocation, error handling

3. Updated `README.md`
   - Callout box linking to FIRST_RUN_GUIDE.md

4. Updated `CLAUDE.md`
   - Links in Related Documentation section

**Validation Report Format:**

```json
{
  "timestamp": "2026-02-13T10:00:00Z",
  "validation_passed": true,
  "issues": {
    "command_not_found": [],
    "file_not_found": [],
    "contradictions": [],
    "review_not_addressed": []
  },
  "files_generated": [
    "docs/FIRST_RUN_GUIDE.md",
    "docs/SKILL_INTEGRATION_GUIDE.md"
  ],
  "files_updated": [
    "README.md",
    "CLAUDE.md"
  ]
}
```

## State-of-the-Art Patterns Incorporated

1. **Content Extraction via Regex** (Python re module best practices)
   - DOTALL mode for multi-line matches
   - Non-greedy quantifiers for section boundaries

2. **Template-Based Generation** (Jinja2 pattern, simplified)
   - Placeholder syntax `{{VARIABLE}}`
   - Semantic sections for maintainability

3. **Validation Layers** (Defense in depth pattern)
   - Command validation using `which`
   - Path validation using `Path.exists()`
   - Content consistency checks

4. **Idempotent Updates** (Functional programming pattern)
   - Check for existing content before insertion
   - Safe to run multiple times

## CLI Usage

```bash
# Generate all documentation (default)
uv run python scripts/skills/generate_first_run_guide.py

# Dry-run (validate without writing)
uv run python scripts/skills/generate_first_run_guide.py --dry-run

# Validate only (check existing guides)
uv run python scripts/skills/generate_first_run_guide.py --validate

# Force regeneration (overwrite existing)
uv run python scripts/skills/generate_first_run_guide.py --force
```

## Integration Points

**Input Dependencies:**
- Requires CLAUDE.md, README.md, ARCHITECTURE.md
- Optional: reports/SKILL_REVIEW_MASTER_REPORT.md
- Required: .claude/skills/*/SKILL.md files

**Output Dependencies:**
- docs/FIRST_RUN_GUIDE.md referenced by README.md
- docs/SKILL_INTEGRATION_GUIDE.md referenced by CLAUDE.md
- Both files become authoritative for first-time users

## See Also

- **skill-reviewer**: Review team that generates input report
- **docs-pipeline-orchestrator**: Uses SKILL_INTEGRATION_GUIDE.md as reference
- **CLAUDE.md**: Primary source for environment setup, commands, architecture
