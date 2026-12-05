#!/usr/bin/env python3
"""
Documentation First Run Guide Generator

Generates consolidated first-run guides by extracting, consolidating, and validating
content from multiple documentation sources.

Usage:
    uv run python scripts/skills/generate_first_run_guide.py [--dry-run] [--validate] [--force]
"""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any


def get_repo_root() -> Path:
    """Get repository root directory."""
    return Path(__file__).parent.parent.parent


# =============================================================================
# PHASE 1: Content Extraction
# =============================================================================

def extract_from_claude_md(repo_root: Path) -> Dict[str, str]:
    """Extract key sections from CLAUDE.md."""
    claude_md_path = repo_root / "CLAUDE.md"

    if not claude_md_path.exists():
        print("⚠️  CLAUDE.md not found")
        return {}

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

    print(f"✓ Extracted {len(sections)} sections from CLAUDE.md")
    return sections


def extract_from_readme(repo_root: Path) -> Dict[str, str]:
    """Extract Quick Start and Prerequisites from README.md."""
    readme_path = repo_root / "README.md"

    if not readme_path.exists():
        print("⚠️  README.md not found")
        return {}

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

    print(f"✓ Extracted {len(sections)} sections from README.md")
    return sections


def extract_skills_metadata(repo_root: Path) -> List[Dict[str, str]]:
    """Extract metadata from all skill SKILL.md files."""
    skills_dir = repo_root / ".claude" / "skills"

    if not skills_dir.exists():
        print("⚠️  Skills directory not found")
        return []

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
            re.DOTALL | re.MULTILINE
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

    print(f"✓ Extracted metadata from {len(skills)} skills")
    return skills


def extract_review_findings(repo_root: Path) -> Dict[str, Any]:
    """Extract critical findings from skill review report."""
    report_path = repo_root / "reports" / "SKILL_REVIEW_MASTER_REPORT.md"

    if not report_path.exists():
        print("⚠️  Skill review report not found (will be omitted from guide)")
        return {
            'critical_count': 0,
            'warning_count': 0,
            'info_count': 0,
            'report_path': None
        }

    content = report_path.read_text()

    # Extract counts
    critical_match = re.search(r'Total Critical Issues:\*\* (\d+)', content)
    warning_match = re.search(r'Total Warnings:\*\* (\d+)', content)
    info_match = re.search(r'Total Info Items:\*\* (\d+)', content)

    findings = {
        'critical_count': int(critical_match.group(1)) if critical_match else 0,
        'warning_count': int(warning_match.group(1)) if warning_match else 0,
        'info_count': int(info_match.group(1)) if info_match else 0,
        'report_path': 'reports/SKILL_REVIEW_MASTER_REPORT.md'
    }

    print(f"✓ Extracted review findings: {findings['critical_count']} critical, "
          f"{findings['warning_count']} warnings, {findings['info_count']} info")

    return findings


# =============================================================================
# PHASE 2: Template Population
# =============================================================================

def populate_first_run_guide_template(
    template_path: Path,
    extracted_content: Dict[str, Any]
) -> str:
    """Populate template with extracted content."""
    if not template_path.exists():
        raise FileNotFoundError(f"Template not found: {template_path}")

    template = template_path.read_text()

    # Replace prerequisites
    prerequisites = extracted_content.get('prerequisites', '')
    if not prerequisites:
        prerequisites = """
**Software:**
- Python 3.11+ installed
- `uv` package manager
- Git

**Services:**
- Qdrant Cloud account (or local Qdrant instance)
- OpenAI API key (for OpenAI-based servers) OR use FastEmbed server (no key required)
"""
    template = template.replace('{{PREREQUISITES}}', prerequisites)

    # Replace environment setup
    env_setup = extracted_content.get('environment_setup', '')
    template = template.replace('{{ENVIRONMENT_SETUP}}', env_setup)

    # Replace pipeline commands
    pipeline_commands = extracted_content.get('common_commands', '')
    template = template.replace('{{PIPELINE_COMMANDS}}', pipeline_commands)

    # Add skill references (filter pipeline skills only)
    all_skills = extracted_content.get('skills', [])
    pipeline_skills = [
        s for s in all_skills
        if s['name'].startswith('docs-')
    ]

    skills_list = '\n\n'.join([
        f"**{s['name']}**\n- {s['description']}\n- Documentation: [`{s['file_path']}`]({s['file_path']})"
        for s in pipeline_skills
    ])
    template = template.replace('{{AVAILABLE_SKILLS}}', skills_list)

    # Add review findings summary
    review = extracted_content.get('review_findings', {})
    if review.get('report_path'):
        review_summary = f"""
### Skill Review Status

The documentation pipeline skills have been reviewed for correctness, completeness, and usability:

- **Critical Issues:** {review.get('critical_count', 0)}
- **Warnings:** {review.get('warning_count', 0)}
- **Info Items:** {review.get('info_count', 0)}

See [{review['report_path']}]({review['report_path']}) for detailed findings.
"""
    else:
        review_summary = ""

    template = template.replace('{{REVIEW_SUMMARY}}', review_summary)

    print("✓ Template populated with extracted content")
    return template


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

    guide = f"""# Skill Integration Guide

**Generated:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

This guide explains how the incremental documentation pipeline skills work together.

## Pipeline Skills Overview

The incremental pipeline consists of 3 processing agents coordinated by 1 orchestrator:

"""

    # Add skill descriptions
    for skill in pipeline_skills:
        if "orchestrator" in skill['name']:
            agent_label = "**Orchestrator**"
        else:
            # Determine agent number
            if "change-detector" in skill['name']:
                agent_label = "**Agent 1**"
            elif "incremental-processor" in skill['name']:
                agent_label = "**Agent 2**"
            elif "qdrant-sync" in skill['name']:
                agent_label = "**Agent 3**"
            else:
                agent_label = "**Agent**"

        guide += f"""
### {agent_label}: {skill['name']}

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

## Cost Analysis

View pipeline cost savings:

```bash
# Latest run cost analysis
jq '.cost_analysis' data/pipeline_state/last_successful_run.json

# Average savings across all runs
jq '.cost_analysis.savings_percent' data/pipeline_state/audit_trail.jsonl | \\
  awk '{{sum+=$1; count++}} END {{print "Avg savings: " sum/count "%"}}'
```

**Typical Incremental Run** (3 sources changed, 20 pages):
- Full pipeline cost: 7,423 pages × $0.00002 = $0.148
- Incremental cost: 20 pages × $0.00002 = $0.0004
- **Savings: $0.1476 (99.7%)**

## See Also

- [CLAUDE.md](../CLAUDE.md) - Full project documentation
- [FIRST_RUN_GUIDE.md](FIRST_RUN_GUIDE.md) - Complete first-run walkthrough
- [INCREMENTAL_PIPELINE_VALIDATION.md](INCREMENTAL_PIPELINE_VALIDATION.md) - Pipeline validation guide
- [ARCHITECTURE.md](ARCHITECTURE.md) - System architecture details

---

*Generated by `scripts/skills/generate_first_run_guide.py`*
"""

    print("✓ Generated skill integration guide")
    return guide


# =============================================================================
# PHASE 3: Validation
# =============================================================================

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

            # Skip variable assignments and shell built-ins
            if '=' in command or command in ['export', 'cd', 'echo', 'source']:
                continue

            try:
                result = subprocess.run(
                    ['which', command],
                    capture_output=True,
                    cwd=repo_root,
                    timeout=5
                )
                if result.returncode != 0:
                    issues.append({
                        'type': 'command_not_found',
                        'block': i,
                        'command': command,
                        'line': line
                    })
            except Exception as e:
                issues.append({
                    'type': 'validation_error',
                    'block': i,
                    'command': command,
                    'error': str(e)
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
    claude_md_path: Path
) -> List[Dict[str, str]]:
    """Check for contradictions between generated guide and CLAUDE.md."""
    issues = []

    if not claude_md_path.exists():
        return issues

    claude_md_content = claude_md_path.read_text()

    # Check environment variables consistency
    first_run_env_vars = set(re.findall(r'`([A-Z_][A-Z0-9_]*)`', first_run_content))
    claude_env_vars = set(re.findall(r'`([A-Z_][A-Z0-9_]*)`', claude_md_content))

    # Filter to likely env vars (at least 2 underscores or ends with KEY/URL/API)
    first_run_env_vars = {
        v for v in first_run_env_vars
        if v.count('_') >= 1 or v.endswith(('KEY', 'URL', 'API'))
    }
    claude_env_vars = {
        v for v in claude_env_vars
        if v.count('_') >= 1 or v.endswith(('KEY', 'URL', 'API'))
    }

    missing_in_first_run = claude_env_vars - first_run_env_vars
    if missing_in_first_run and len(missing_in_first_run) > 2:  # Ignore minor differences
        issues.append({
            'type': 'missing_env_vars',
            'details': f"Missing in FIRST_RUN_GUIDE: {missing_in_first_run}"
        })

    return issues


def validate_critical_findings_addressed(
    content: str,
    review_findings: Dict[str, Any]
) -> List[Dict[str, str]]:
    """Ensure documentation addresses critical review findings."""
    issues = []

    if review_findings.get('critical_count', 0) > 0:
        # Check if guide mentions review report
        if 'SKILL_REVIEW_MASTER_REPORT' not in content and 'Skill Review Status' not in content:
            issues.append({
                'type': 'review_not_referenced',
                'details': f"Critical issues exist ({review_findings['critical_count']}) but not mentioned in guide"
            })

    return issues


# =============================================================================
# PHASE 4: Output Generation
# =============================================================================

def write_first_run_guide(content: str, repo_root: Path) -> Path:
    """Write FIRST_RUN_GUIDE.md."""
    output_path = repo_root / "docs" / "FIRST_RUN_GUIDE.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content)
    print(f"✓ Wrote {output_path}")
    return output_path


def write_skill_integration_guide(content: str, repo_root: Path) -> Path:
    """Write SKILL_INTEGRATION_GUIDE.md."""
    output_path = repo_root / "docs" / "SKILL_INTEGRATION_GUIDE.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(content)
    print(f"✓ Wrote {output_path}")
    return output_path


def update_readme(repo_root: Path, dry_run: bool = False) -> bool:
    """Update README.md with link to FIRST_RUN_GUIDE.md."""
    readme_path = repo_root / "README.md"

    if not readme_path.exists():
        print("⚠️  README.md not found, skipping update")
        return False

    content = readme_path.read_text()

    # Add callout at top of Quick Start section
    callout = """> **New to graphiti-qdrant?** Start with [FIRST_RUN_GUIDE.md](docs/FIRST_RUN_GUIDE.md) for a complete walkthrough from zero to working MCP server."""

    if callout in content:
        print("ℹ️  README.md already contains FIRST_RUN_GUIDE link")
        return False

    # Insert after ## Quick Start header
    updated = re.sub(
        r'(## Quick Start\n)',
        r'\1\n' + callout + '\n',
        content
    )

    if updated != content:
        if not dry_run:
            readme_path.write_text(updated)
            print(f"✓ Updated {readme_path}")
        else:
            print(f"[DRY RUN] Would update {readme_path}")
        return True

    return False


def update_claude_md(repo_root: Path, dry_run: bool = False) -> bool:
    """Update CLAUDE.md Related Documentation section."""
    claude_md_path = repo_root / "CLAUDE.md"

    if not claude_md_path.exists():
        print("⚠️  CLAUDE.md not found, skipping update")
        return False

    content = claude_md_path.read_text()

    # Check if already updated
    if 'FIRST_RUN_GUIDE.md' in content and 'SKILL_INTEGRATION_GUIDE.md' in content:
        print("ℹ️  CLAUDE.md already contains guide links")
        return False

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
        updated = content[:insert_pos] + new_links + content[insert_pos:]

        if not dry_run:
            claude_md_path.write_text(updated)
            print(f"✓ Updated {claude_md_path}")
        else:
            print(f"[DRY RUN] Would update {claude_md_path}")
        return True
    else:
        print("⚠️  Could not find 'Related Documentation' section in CLAUDE.md")
        return False


# =============================================================================
# Main Orchestration
# =============================================================================

def main():
    parser = argparse.ArgumentParser(
        description="Generate first-run documentation guides"
    )
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help="Validate and show output without writing files"
    )
    parser.add_argument(
        '--validate',
        action='store_true',
        help="Validate existing guides without regenerating"
    )
    parser.add_argument(
        '--force',
        action='store_true',
        help="Force regeneration even if files exist"
    )

    args = parser.parse_args()
    repo_root = get_repo_root()

    print("\n" + "="*80)
    print("Documentation First Run Guide Generator")
    print("="*80 + "\n")

    # Validate mode
    if args.validate:
        print("Running validation on existing guides...\n")
        first_run_path = repo_root / "docs" / "FIRST_RUN_GUIDE.md"

        if not first_run_path.exists():
            print("❌ FIRST_RUN_GUIDE.md not found")
            return 1

        content = first_run_path.read_text()

        # Run validations
        cmd_issues = validate_bash_commands(content, repo_root)
        path_issues = validate_file_paths(content, repo_root)

        total_issues = len(cmd_issues) + len(path_issues)

        if total_issues == 0:
            print("✅ Validation passed: No issues found")
            return 0
        else:
            print(f"\n⚠️  Found {total_issues} validation issues:")
            for issue in cmd_issues + path_issues:
                print(f"  - {issue['type']}: {issue}")
            return 1

    # Phase 1: Extract content
    print("PHASE 1: Content Extraction")
    print("-" * 80)

    claude_sections = extract_from_claude_md(repo_root)
    readme_sections = extract_from_readme(repo_root)
    skills = extract_skills_metadata(repo_root)
    review_findings = extract_review_findings(repo_root)

    extracted_content = {
        **claude_sections,
        **readme_sections,
        'skills': skills,
        'review_findings': review_findings
    }

    print()

    # Phase 2: Populate templates
    print("PHASE 2: Template Population")
    print("-" * 80)

    template_path = repo_root / "docs" / "templates" / "first_run_guide_template.md"
    first_run_content = populate_first_run_guide_template(template_path, extracted_content)

    skill_integration_content = generate_skill_integration_guide(skills, repo_root)

    print()

    # Phase 3: Validation
    print("PHASE 3: Validation")
    print("-" * 80)

    cmd_issues = validate_bash_commands(first_run_content, repo_root)
    path_issues = validate_file_paths(first_run_content, repo_root)
    contradiction_issues = validate_no_contradictions(
        first_run_content,
        repo_root / "CLAUDE.md"
    )
    review_issues = validate_critical_findings_addressed(
        first_run_content,
        review_findings
    )

    all_issues = cmd_issues + path_issues + contradiction_issues + review_issues

    if all_issues:
        print(f"⚠️  Found {len(all_issues)} validation issues:")
        for issue in all_issues[:10]:  # Show first 10
            print(f"  - {issue['type']}: {issue.get('details', issue.get('command', 'N/A'))}")
        if len(all_issues) > 10:
            print(f"  ... and {len(all_issues) - 10} more")
        print("\n⚠️  Validation issues found, but continuing (non-blocking)")
    else:
        print("✓ Validation passed: No issues found")

    print()

    # Phase 4: Write files
    if args.dry_run:
        print("PHASE 4: Output Generation (DRY RUN)")
        print("-" * 80)
        print("[DRY RUN] Would write:")
        print(f"  - docs/FIRST_RUN_GUIDE.md ({len(first_run_content)} chars)")
        print(f"  - docs/SKILL_INTEGRATION_GUIDE.md ({len(skill_integration_content)} chars)")
        print(f"[DRY RUN] Would update:")
        print(f"  - README.md")
        print(f"  - CLAUDE.md")
    else:
        print("PHASE 4: Output Generation")
        print("-" * 80)

        # Check if files exist and --force not provided
        first_run_path = repo_root / "docs" / "FIRST_RUN_GUIDE.md"
        skill_int_path = repo_root / "docs" / "SKILL_INTEGRATION_GUIDE.md"

        if not args.force and first_run_path.exists():
            print(f"⚠️  {first_run_path} already exists (use --force to overwrite)")
        else:
            write_first_run_guide(first_run_content, repo_root)

        if not args.force and skill_int_path.exists():
            print(f"⚠️  {skill_int_path} already exists (use --force to overwrite)")
        else:
            write_skill_integration_guide(skill_integration_content, repo_root)

        update_readme(repo_root, dry_run=args.dry_run)
        update_claude_md(repo_root, dry_run=args.dry_run)

    print()
    print("="*80)
    print("✅ Documentation generation complete!")
    print("="*80)

    return 0


if __name__ == "__main__":
    sys.exit(main())
