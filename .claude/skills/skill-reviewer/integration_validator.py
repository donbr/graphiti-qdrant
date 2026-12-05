"""Integration Validator - Tier 1.2 Reviewer

Validates that skills integrate correctly with actual pipeline scripts:
- CLI commands in SKILL.md match argparse configurations
- Output files match directory structure
- Referenced scripts exist and are executable
"""

import re
import ast
from pathlib import Path
from typing import List, Dict, Set


class IntegrationValidator:
    """Validates skill integration with pipeline scripts."""

    def __init__(self, skill_path: Path, repo_root: Path):
        """Initialize validator.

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

        # Validate CLI commands
        self._validate_cli_commands(content)

        # Validate output paths
        self._validate_output_paths(content)

        # Validate script references
        self._validate_script_references(content)

        # Generate summary
        summary = self._generate_summary()

        return {
            "skill": self.skill_path.name,
            "findings": self.findings,
            "summary": summary
        }

    def _validate_cli_commands(self, content: str):
        """Validate CLI commands match actual script arguments."""
        # Extract CLI commands from bash code blocks
        cli_commands = re.findall(
            r'```bash\n(uv run python scripts/[^\n]+)',
            content,
            re.MULTILINE
        )

        for cmd in cli_commands:
            # Parse command
            parts = cmd.split()
            if len(parts) < 4:  # uv run python script.py
                continue

            script_path = parts[3]  # scripts/xxx.py
            args = parts[4:]  # remaining args

            # Check script exists
            full_script_path = self.repo_root / script_path
            if not full_script_path.exists():
                self.findings.append({
                    "severity": "Critical",
                    "category": "CLI Command",
                    "message": f"Referenced script not found: {script_path}",
                    "command": cmd,
                    "fix": f"Verify script exists or update command"
                })
                continue

            # Parse script to extract argparse arguments
            try:
                script_args = self._extract_argparse_args(full_script_path)

                # Check each argument in command
                for arg in args:
                    if arg.startswith('--'):
                        arg_name = arg.split('=')[0]  # Handle --arg=value
                        if script_args and arg_name not in script_args:
                            self.findings.append({
                                "severity": "Warning",
                                "category": "CLI Argument",
                                "message": f"Argument '{arg_name}' not found in {script_path}",
                                "command": cmd,
                                "available_args": list(script_args) if script_args else [],
                                "fix": f"Check if argument name is correct or update script"
                            })
            except Exception as e:
                self.findings.append({
                    "severity": "Info",
                    "category": "CLI Validation",
                    "message": f"Could not parse arguments from {script_path}: {e}",
                    "command": cmd,
                    "fix": "Manual verification required"
                })

    def _extract_argparse_args(self, script_path: Path) -> Set[str]:
        """Extract argparse argument names from a Python script.

        Returns:
            Set of argument names (e.g., {'--check-only', '--dry-run'})
        """
        try:
            content = script_path.read_text()
            tree = ast.parse(content)

            args = set()
            for node in ast.walk(tree):
                # Look for add_argument calls
                if isinstance(node, ast.Call):
                    if (isinstance(node.func, ast.Attribute) and
                        node.func.attr == 'add_argument'):
                        # First argument is usually the flag name
                        if node.args and isinstance(node.args[0], ast.Constant):
                            arg_name = node.args[0].value
                            if isinstance(arg_name, str):
                                args.add(arg_name)

            return args
        except Exception as e:
            return set()

    def _validate_output_paths(self, content: str):
        """Validate that documented output paths follow directory structure."""
        # Extract output path references
        output_patterns = [
            r'(?:outputs?|writes?|creates?|generates?)[:\s]+`([a-zA-Z0-9_/.-]+\.(?:json|jsonl|md))`',
            r'→\s+`([a-zA-Z0-9_/.-]+\.(?:json|jsonl|md))`',
        ]

        documented_outputs = set()
        for pattern in output_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE | re.MULTILINE)
            documented_outputs.update(matches)

        # Check if parent directories exist
        for output_path in documented_outputs:
            if '{' in output_path:  # Skip template paths
                continue

            path = Path(output_path)
            parent = self.repo_root / path.parent

            if not parent.exists():
                self.findings.append({
                    "severity": "Warning",
                    "category": "Output Path",
                    "message": f"Output directory does not exist: {path.parent}",
                    "path": output_path,
                    "fix": f"Create directory or verify output path is correct"
                })

    def _validate_script_references(self, content: str):
        """Validate that referenced scripts exist."""
        # Extract script references
        script_patterns = [
            r'`(scripts/[a-zA-Z0-9_/.-]+\.py)`',
            r'(?:script|module|file)[:\s]+`([a-zA-Z0-9_/.-]+\.py)`',
        ]

        referenced_scripts = set()
        for pattern in script_patterns:
            matches = re.findall(pattern, content, re.MULTILINE)
            referenced_scripts.update(matches)

        for script_path in referenced_scripts:
            if '{' in script_path:  # Skip template paths
                continue

            full_path = self.repo_root / script_path
            if not full_path.exists():
                self.findings.append({
                    "severity": "Warning",
                    "category": "Script Reference",
                    "message": f"Referenced script not found: {script_path}",
                    "fix": f"Verify script exists or update documentation"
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
            f"# Integration Validation Report: {result['skill']}",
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
            report_lines.append("✅ No issues found - skill integrates correctly with pipeline!")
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
                        if 'command' in finding:
                            report_lines.extend([
                                "```bash",
                                finding['command'],
                                "```"
                            ])
                        if 'available_args' in finding and finding['available_args']:
                            report_lines.append(f"*Available arguments:* {', '.join(finding['available_args'])}")
                        if 'path' in finding:
                            report_lines.append(f"*Path:* `{finding['path']}`")
                        if 'fix' in finding:
                            report_lines.append(f"*Fix:* {finding['fix']}")
                        report_lines.append("")

        # Write report
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text('\n'.join(report_lines))
        print(f"✅ Integration validation report written to {output_path}")


def main():
    """CLI entry point for testing."""
    import sys

    if len(sys.argv) < 2:
        print("Usage: python integration_validator.py <skill_path>")
        print("Example: python integration_validator.py .claude/skills/docs-change-detector")
        sys.exit(1)

    skill_path = Path(sys.argv[1])
    repo_root = Path(__file__).parent.parent.parent.parent

    validator = IntegrationValidator(skill_path, repo_root)
    output_path = repo_root / "reports" / f"{skill_path.name}_integration.md"
    validator.generate_report(output_path)


if __name__ == "__main__":
    main()
