"""End User Tester - Tier 3.2 Reviewer

Simulates first-time user experience:
- Prerequisites clearly stated
- "When would I use this?" question answered
- Error messages helpful
- Troubleshooting guidance adequate
"""

import re
from pathlib import Path
from typing import List, Dict


class EndUserTester:
    """Simulates first-time user testing experience."""

    def __init__(self, skill_path: Path, repo_root: Path):
        """Initialize tester.

        Args:
            skill_path: Path to skill directory
            repo_root: Path to repository root
        """
        self.skill_path = skill_path
        self.repo_root = repo_root
        self.skill_md = skill_path / "SKILL.md"
        self.findings: List[Dict[str, str]] = []

    def validate(self) -> Dict:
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

        # Check prerequisites
        self._check_prerequisites(content)

        # Check "when to use"
        self._check_when_to_use(content)

        # Check examples
        self._check_examples(content)

        # Check error handling guidance
        self._check_error_guidance(content)

        # Check quick start
        self._check_quick_start(content)

        # Generate summary
        summary = self._generate_summary()

        return {
            "skill": self.skill_path.name,
            "findings": self.findings,
            "summary": summary
        }

    def _check_prerequisites(self, content: str):
        """Check that prerequisites are clearly stated."""
        has_prereqs = bool(re.search(
            r'(?:prerequisite|requirement|before you|you need|must have)',
            content,
            re.IGNORECASE
        ))

        if not has_prereqs:
            self.findings.append({
                "severity": "Warning",
                "category": "Prerequisites",
                "message": "No prerequisites section found",
                "fix": "Add a prerequisites section listing required setup, environment variables, etc."
            })

        # Check for environment variable mentions
        env_vars = re.findall(r'\$\{?([A-Z_]+)\}?', content)
        if env_vars and not re.search(r'environment|\.env|export', content, re.IGNORECASE):
            self.findings.append({
                "severity": "Info",
                "category": "Prerequisites",
                "message": f"Environment variables used ({', '.join(set(env_vars))}) but setup not explained",
                "fix": "Explain how to set required environment variables"
            })

    def _check_when_to_use(self, content: str):
        """Check that 'when to use this skill' is answered."""
        # Look for trigger phrases or use cases
        trigger_indicators = [
            r'when to use',
            r'use (?:this|the skill) when',
            r'trigger',
            r'use case',
            r'scenario'
        ]

        has_when_to_use = any(
            re.search(pattern, content, re.IGNORECASE)
            for pattern in trigger_indicators
        )

        if not has_when_to_use:
            self.findings.append({
                "severity": "Warning",
                "category": "Use Cases",
                "message": "No clear 'when to use this skill' guidance",
                "fix": "Add a section explaining when/why a user would invoke this skill"
            })

    def _check_examples(self, content: str):
        """Check that practical examples are provided."""
        # Look for example sections
        has_example_section = bool(re.search(r'#+\s*examples?', content, re.IGNORECASE))

        # Look for example commands
        example_commands = re.findall(r'```(?:bash|sh)\n(.*?)```', content, re.DOTALL)

        if not has_example_section and not example_commands:
            self.findings.append({
                "severity": "Warning",
                "category": "Examples",
                "message": "No examples section or example commands found",
                "fix": "Add practical examples showing how to use the skill"
            })
        elif example_commands:
            # Check if examples have explanatory text nearby
            examples_with_context = 0
            for cmd in example_commands:
                # Simple heuristic: look for explanatory text before code block
                cmd_pos = content.find(f"```bash\n{cmd}```")
                if cmd_pos > 100:
                    context = content[max(0, cmd_pos-200):cmd_pos]
                    if len(context.split('.')) > 1:  # Has sentences before it
                        examples_with_context += 1

            if examples_with_context < len(example_commands) / 2:
                self.findings.append({
                    "severity": "Info",
                    "category": "Examples",
                    "message": "Some code examples lack explanatory context",
                    "fix": "Add text explaining what each example does and when to use it"
                })

    def _check_error_guidance(self, content: str):
        """Check that error handling guidance is provided."""
        # Look for troubleshooting/error sections
        has_troubleshooting = bool(re.search(
            r'#+\s*(?:troubleshooting|common (?:errors|issues)|faq)',
            content,
            re.IGNORECASE
        ))

        if not has_troubleshooting:
            self.findings.append({
                "severity": "Info",
                "category": "Error Handling",
                "message": "No troubleshooting or FAQ section",
                "fix": "Add a section with common errors and solutions"
            })

        # Look for specific error messages documented
        error_patterns = [
            r'error:',
            r'failed to',
            r'cannot',
            r'unable to'
        ]

        documented_errors = sum(
            len(re.findall(pattern, content, re.IGNORECASE))
            for pattern in error_patterns
        )

        if documented_errors == 0:
            self.findings.append({
                "severity": "Info",
                "category": "Error Handling",
                "message": "No specific error messages documented",
                "fix": "Document common error messages users might encounter"
            })

    def _check_quick_start(self, content: str):
        """Check that there's a quick way to get started."""
        # Look for quick start indicators
        quick_start_patterns = [
            r'quick start',
            r'getting started',
            r'tldr',
            r'minimal example'
        ]

        has_quick_start = any(
            re.search(pattern, content, re.IGNORECASE)
            for pattern in quick_start_patterns
        )

        if not has_quick_start:
            self.findings.append({
                "severity": "Info",
                "category": "Quick Start",
                "message": "No quick start or getting started section",
                "fix": "Add a quick start section for users who want to try it immediately"
            })

        # Check if first example appears early in document
        first_code_block = re.search(r'```', content)
        if first_code_block:
            # Position as percentage of document
            position = first_code_block.start() / len(content)
            if position > 0.5:  # Code appears in second half
                self.findings.append({
                    "severity": "Info",
                    "category": "Quick Start",
                    "message": "First code example appears late in documentation",
                    "fix": "Consider moving a simple example earlier in the document"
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
            f"# End User Test Report: {result['skill']}",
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
            "## First-Time User Experience",
            ""
        ]

        if not result['findings']:
            report_lines.append("✅ No issues found - skill is user-friendly!")
        else:
            # Group by category for better organization
            categories = {}
            for finding in result['findings']:
                category = finding.get('category', 'General')
                if category not in categories:
                    categories[category] = []
                categories[category].append(finding)

            for category, findings in sorted(categories.items()):
                report_lines.extend([
                    f"### {category}",
                    ""
                ])

                for finding in findings:
                    severity_icon = {
                        "Critical": "🔴",
                        "Warning": "⚠️",
                        "Info": "ℹ️"
                    }.get(finding['severity'], "•")

                    report_lines.append(f"{severity_icon} **{finding['severity']}:** {finding['message']}")
                    if 'fix' in finding:
                        report_lines.append(f"  *Recommendation:* {finding['fix']}")
                    report_lines.append("")

        # Write report
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text('\n'.join(report_lines))
        print(f"✅ End user test report written to {output_path}")


def main():
    """CLI entry point for testing."""
    import sys

    if len(sys.argv) < 2:
        print("Usage: python end_user_tester.py <skill_path>")
        print("Example: python end_user_tester.py .claude/skills/docs-change-detector")
        sys.exit(1)

    skill_path = Path(sys.argv[1])
    repo_root = Path(__file__).parent.parent.parent.parent

    tester = EndUserTester(skill_path, repo_root)
    output_path = repo_root / "reports" / f"{skill_path.name}_first_time_user.md"
    tester.generate_report(output_path)


if __name__ == "__main__":
    main()
