"""Architecture Reviewer - Tier 2.1 Reviewer

Validates that skills document complete architecture:
- All workflow phases are documented
- Error handling procedures are clear
- Rollback mechanisms are documented
- State persistence is explained
"""

import re
from pathlib import Path
from typing import List, Dict, Set


class ArchitectureReviewer:
    """Reviews skill architecture documentation."""

    def __init__(self, skill_path: Path, repo_root: Path):
        """Initialize reviewer.

        Args:
            skill_path: Path to skill directory
            repo_root: Path to repository root
        """
        self.skill_path = skill_path
        self.repo_root = repo_root
        self.skill_md = skill_path / "SKILL.md"
        self.findings: List[Dict[str, str]] = []

    def validate(self) -> Dict[str, any]:
        """Run all validation checks.

        Returns:
            Dict with 'findings' list and 'summary' dict
        """
        if not self.skill_md.exists():
            return {
                "skill": self.skill_path.name,
                "findings": [{"severity": "Critical", "message": f"SKILL.md not found at {self.skill_md}"}],
                "summary": {"critical": 1, "warning": 0, "info": 0}
            }

        content = self.skill_md.read_text()

        # Check workflow phases
        self._check_workflow_phases(content)

        # Check error handling
        self._check_error_handling(content)

        # Check rollback mechanisms
        self._check_rollback(content)

        # Check state persistence
        self._check_state_persistence(content)

        # Check ASCII diagrams
        self._check_diagrams(content)

        # Generate summary
        summary = self._generate_summary()

        return {
            "skill": self.skill_path.name,
            "findings": self.findings,
            "summary": summary
        }

    def _check_workflow_phases(self, content: str):
        """Check that workflow phases are documented."""
        # Look for phase markers
        phase_patterns = [
            r'#+\s*Phase\s+\d+',
            r'#+\s*Step\s+\d+',
            r'#{2,}\s*\d+\.',  # Numbered headers
        ]

        phases_found = []
        for pattern in phase_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            phases_found.extend(matches)

        if not phases_found:
            self.findings.append({
                "severity": "Warning",
                "category": "Workflow",
                "message": "No clear workflow phases found (e.g., 'Phase 1', 'Step 1')",
                "fix": "Add numbered workflow phases to clarify execution sequence"
            })
        elif len(phases_found) < 2:
            self.findings.append({
                "severity": "Info",
                "category": "Workflow",
                "message": "Only one workflow phase documented - consider breaking down into steps",
                "fix": "Consider documenting sub-phases or detailed steps"
            })

        # Check for workflow overview
        if not re.search(r'workflow|overview|process', content, re.IGNORECASE):
            self.findings.append({
                "severity": "Info",
                "category": "Workflow",
                "message": "No workflow overview section found",
                "fix": "Add a workflow overview section to explain the high-level process"
            })

    def _check_error_handling(self, content: str):
        """Check that error handling is documented."""
        error_keywords = [
            'error', 'exception', 'fail', 'retry', 'timeout',
            'validation', 'abort', 'cancel'
        ]

        error_mentions = sum(1 for keyword in error_keywords if keyword in content.lower())

        if error_mentions == 0:
            self.findings.append({
                "severity": "Warning",
                "category": "Error Handling",
                "message": "No error handling documentation found",
                "fix": "Document how the skill handles errors, validations, and edge cases"
            })
        elif error_mentions < 3:
            self.findings.append({
                "severity": "Info",
                "category": "Error Handling",
                "message": "Limited error handling documentation",
                "fix": "Consider adding more details about error scenarios and recovery"
            })

        # Check for specific error handling sections
        if not re.search(r'#+\s*(error|exception|troubleshooting)', content, re.IGNORECASE):
            self.findings.append({
                "severity": "Info",
                "category": "Error Handling",
                "message": "No dedicated error handling or troubleshooting section",
                "fix": "Add a troubleshooting section with common errors and solutions"
            })

    def _check_rollback(self, content: str):
        """Check that rollback mechanisms are documented."""
        rollback_keywords = ['rollback', 'undo', 'revert', 'restore', 'snapshot']

        has_rollback = any(keyword in content.lower() for keyword in rollback_keywords)

        # Check if skill involves state changes (writes, uploads, deletes)
        state_change_keywords = ['write', 'upload', 'delete', 'upsert', 'sync']
        involves_state_changes = any(keyword in content.lower() for keyword in state_change_keywords)

        if involves_state_changes and not has_rollback:
            self.findings.append({
                "severity": "Warning",
                "category": "Rollback",
                "message": "Skill involves state changes but no rollback mechanism documented",
                "fix": "Document how to roll back changes if something goes wrong"
            })

    def _check_state_persistence(self, content: str):
        """Check that state persistence is documented."""
        # Look for JSON file references (state files)
        state_files = re.findall(r'`([a-zA-Z0-9_/.-]+\.(?:json|jsonl))`', content)

        if state_files:
            # Check if state files are explained
            state_explanations = 0
            for state_file in set(state_files):
                # Look for nearby explanation (within 200 chars)
                file_pattern = re.escape(state_file)
                context_pattern = f'{file_pattern}.{{1,200}}'
                matches = re.findall(context_pattern, content, re.DOTALL)

                if matches:
                    # Check if explanation contains key terms
                    if any(term in matches[0].lower() for term in ['state', 'track', 'persist', 'store', 'save']):
                        state_explanations += 1

            if state_explanations < len(set(state_files)) / 2:
                self.findings.append({
                    "severity": "Info",
                    "category": "State Persistence",
                    "message": f"Found {len(set(state_files))} state files but limited explanation of their purpose",
                    "files": list(set(state_files)),
                    "fix": "Add explanations for what each state file contains and when it's used"
                })

    def _check_diagrams(self, content: str):
        """Check that ASCII diagrams or workflow visualizations exist."""
        # Look for ASCII art patterns
        has_diagram = (
            re.search(r'[┌┐└┘├┤│─]+', content) or  # Box drawing characters
            re.search(r'[-=]{3,}>', content) or     # Arrows
            re.search(r'\+[-=]+\+', content)        # ASCII boxes
        )

        # Look for Mermaid diagrams
        has_mermaid = '```mermaid' in content

        if not has_diagram and not has_mermaid:
            self.findings.append({
                "severity": "Info",
                "category": "Visualization",
                "message": "No workflow diagrams found (ASCII art or Mermaid)",
                "fix": "Consider adding a visual workflow diagram to aid understanding"
            })

    def _generate_summary(self) -> Dict[str, int]:
        """Generate summary statistics."""
        summary = {"critical": 0, "warning": 0, "info": 0}
        for finding in self.findings:
            severity = finding["severity"].lower()
            if severity in summary:
                summary[severity] += 1
        return summary

    def generate_report(self, output_path: Path):
        """Generate markdown report.

        Args:
            output_path: Path to write report
        """
        result = self.validate()

        report_lines = [
            f"# Architecture Review Report: {result['skill']}",
            "",
            f"**Generated:** {Path(__file__).name}",
            f"**Skill Path:** {self.skill_path}",
            "",
            "## Summary",
            "",
            f"- **Critical Issues:** {result['summary']['critical']}",
            f"- **Warnings:** {result['summary']['warning']}",
            f"- **Info:** {result['summary']['info']}",
            "",
            "## Findings",
            ""
        ]

        if not result['findings']:
            report_lines.append("✅ No issues found - architecture is well-documented!")
        else:
            # Group by severity
            for severity in ["Critical", "Warning", "Info"]:
                severity_findings = [f for f in result['findings'] if f['severity'] == severity]
                if severity_findings:
                    report_lines.extend([
                        f"### {severity}",
                        ""
                    ])
                    for finding in severity_findings:
                        report_lines.append(f"**{finding.get('category', 'General')}:** {finding['message']}")
                        if 'files' in finding:
                            report_lines.append(f"*State files:* {', '.join(f'`{f}`' for f in finding['files'])}")
                        if 'fix' in finding:
                            report_lines.append(f"*Fix:* {finding['fix']}")
                        report_lines.append("")

        # Write report
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text('\n'.join(report_lines))
        print(f"✅ Architecture review report written to {output_path}")


def main():
    """CLI entry point for testing."""
    import sys

    if len(sys.argv) < 2:
        print("Usage: python architecture_reviewer.py <skill_path>")
        print("Example: python architecture_reviewer.py .claude/skills/docs-change-detector")
        sys.exit(1)

    skill_path = Path(sys.argv[1])
    repo_root = Path(__file__).parent.parent.parent.parent

    reviewer = ArchitectureReviewer(skill_path, repo_root)
    output_path = repo_root / "reports" / f"{skill_path.name}_architecture.md"
    reviewer.generate_report(output_path)


if __name__ == "__main__":
    main()
