"""Code Validator - Tier 1.1 Reviewer

Validates that code snippets in SKILL.md files are:
- Syntactically correct Python
- Use valid imports from project dependencies
- Reference files/paths that exist in the repository
"""

import ast
import re
from pathlib import Path
from typing import List, Dict, Tuple
import subprocess


class CodeValidator:
    """Validates code quality in skill documentation."""

    def __init__(self, skill_path: Path, repo_root: Path):
        """Initialize validator.

        Args:
            skill_path: Path to skill directory (e.g., .claude/skills/docs-change-detector)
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

        # Extract and validate code blocks
        self._validate_code_blocks(content)

        # Validate file path references
        self._validate_file_paths(content)

        # Validate imports
        self._validate_imports(content)

        # Generate summary
        summary = self._generate_summary()

        return {
            "skill": self.skill_path.name,
            "findings": self.findings,
            "summary": summary
        }

    def _validate_code_blocks(self, content: str):
        """Extract and validate Python code blocks."""
        # Match ```python or ```bash or ``` code blocks
        code_blocks = re.findall(r'```(?:python)?\n(.*?)```', content, re.DOTALL)

        for i, code in enumerate(code_blocks, 1):
            # Skip bash commands
            if any(code.strip().startswith(cmd) for cmd in ['uv run', 'python', 'cd ', 'mkdir', 'rm ', 'ls ', 'jq ']):
                continue

            # Try to parse as Python
            try:
                ast.parse(code)
            except SyntaxError as e:
                self.findings.append({
                    "severity": "Critical",
                    "category": "Code Syntax",
                    "message": f"Code block #{i} has syntax error: {e.msg}",
                    "code_snippet": code[:100] + "..." if len(code) > 100 else code,
                    "fix": "Review and correct Python syntax"
                })
            except Exception as e:
                # Not valid Python - might be bash or pseudocode
                pass

    def _validate_file_paths(self, content: str):
        """Validate that referenced file paths exist."""
        # Match common file path patterns
        patterns = [
            r'`([a-zA-Z0-9_/.-]+\.(?:py|json|md|txt|jsonl))`',  # Inline code paths
            r'(?:^|\s)([a-zA-Z0-9_-]+/[a-zA-Z0-9_/.-]+\.(?:py|json|md|txt|jsonl))(?:\s|$)',  # Bare paths
        ]

        for pattern in patterns:
            matches = re.findall(pattern, content, re.MULTILINE)
            for path_str in matches:
                # Skip variable names and URLs
                if '{' in path_str or 'http' in path_str or 'Source' in path_str:
                    continue

                # Try both absolute and relative to repo root
                path = Path(path_str)
                abs_path = self.repo_root / path_str

                if not abs_path.exists() and not path.exists():
                    self.findings.append({
                        "severity": "Warning",
                        "category": "File Path",
                        "message": f"Referenced file not found: {path_str}",
                        "fix": f"Verify path exists or update documentation"
                    })

    def _validate_imports(self, content: str):
        """Validate that imports reference available packages."""
        # Extract import statements from code blocks
        code_blocks = re.findall(r'```python\n(.*?)```', content, re.DOTALL)

        # Get installed packages
        try:
            result = subprocess.run(
                ['uv', 'pip', 'list', '--format=json'],
                cwd=self.repo_root,
                capture_output=True,
                text=True
            )
            installed_packages = {pkg['name'].lower().replace('-', '_') for pkg in eval(result.stdout)}
        except Exception as e:
            self.findings.append({
                "severity": "Info",
                "category": "Import Validation",
                "message": f"Could not check installed packages: {e}",
                "fix": "Manual verification required"
            })
            return

        for code in code_blocks:
            # Extract import statements
            try:
                tree = ast.parse(code)
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            module = alias.name.split('.')[0]
                            if module not in installed_packages and module not in ['sys', 'os', 'json', 're', 'pathlib']:
                                self.findings.append({
                                    "severity": "Warning",
                                    "category": "Import",
                                    "message": f"Import '{module}' not found in project dependencies",
                                    "fix": f"Add to pyproject.toml or verify import is correct"
                                })
                    elif isinstance(node, ast.ImportFrom):
                        if node.module:
                            module = node.module.split('.')[0]
                            if module not in installed_packages and module not in ['sys', 'os', 'json', 're', 'pathlib']:
                                self.findings.append({
                                    "severity": "Warning",
                                    "category": "Import",
                                    "message": f"Import from '{module}' not found in project dependencies",
                                    "fix": f"Add to pyproject.toml or verify import is correct"
                                })
            except SyntaxError:
                # Already caught in code block validation
                pass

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
            output_path: Path to write report (e.g., reports/skill_code_validation.md)
        """
        result = self.validate()

        report_lines = [
            f"# Code Validation Report: {result['skill']}",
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
            report_lines.append("✅ No issues found - all code validates successfully!")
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
                        if 'code_snippet' in finding:
                            report_lines.extend([
                                "```python",
                                finding['code_snippet'],
                                "```"
                            ])
                        if 'fix' in finding:
                            report_lines.append(f"*Fix:* {finding['fix']}")
                        report_lines.append("")

        # Write report
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text('\n'.join(report_lines))
        print(f"✅ Code validation report written to {output_path}")


def main():
    """CLI entry point for testing."""
    import sys

    if len(sys.argv) < 2:
        print("Usage: python code_validator.py <skill_path>")
        print("Example: python code_validator.py .claude/skills/docs-change-detector")
        sys.exit(1)

    skill_path = Path(sys.argv[1])
    repo_root = Path(__file__).parent.parent.parent.parent  # Go up to repo root

    validator = CodeValidator(skill_path, repo_root)
    output_path = repo_root / "reports" / f"{skill_path.name}_code_validation.md"
    validator.generate_report(output_path)


if __name__ == "__main__":
    main()
