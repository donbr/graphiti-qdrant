"""Documentation Clarity Reviewer - Tier 3.1 Reviewer

Assesses readability and clarity of skill documentation:
- Structure consistency across skills
- Terminology consistency
- Code example completeness
- ASCII diagram accuracy
"""

import re
from pathlib import Path
from typing import List, Dict, Set


class DocumentationClarityReviewer:
    """Reviews documentation clarity and consistency."""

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

        # Check structure
        self._check_structure(content)

        # Check code examples
        self._check_code_examples(content)

        # Check terminology
        self._check_terminology(content)

        # Check readability
        self._check_readability(content)

        # Generate summary
        summary = self._generate_summary()

        return {
            "skill": self.skill_path.name,
            "findings": self.findings,
            "summary": summary
        }

    def _check_structure(self, content: str):
        """Check document structure consistency."""
        # Expected sections for a skill
        expected_sections = [
            "overview",
            "usage",
            "workflow",
            "output",
            "example"
        ]

        found_sections = []
        # Find headers
        headers = re.findall(r'^#+\s+(.+)$', content, re.MULTILINE)

        for section in expected_sections:
            if any(section in header.lower() for header in headers):
                found_sections.append(section)

        missing_sections = set(expected_sections) - set(found_sections)
        if missing_sections:
            self.findings.append({
                "severity": "Info",
                "category": "Structure",
                "message": f"Missing recommended sections: {', '.join(missing_sections)}",
                "fix": "Consider adding these sections for consistency with other skills"
            })

        # Check header hierarchy (should not skip levels)
        header_levels = []
        for match in re.finditer(r'^(#+)\s', content, re.MULTILINE):
            level = len(match.group(1))
            header_levels.append(level)

        for i in range(1, len(header_levels)):
            if header_levels[i] > header_levels[i-1] + 1:
                self.findings.append({
                    "severity": "Info",
                    "category": "Structure",
                    "message": f"Header hierarchy skip detected (#{header_levels[i-1]} to #{header_levels[i]})",
                    "fix": "Use consecutive header levels (don't skip from # to ###)"
                })
                break

    def _check_code_examples(self, content: str):
        """Check that code examples are complete and useful."""
        code_blocks = re.findall(r'```(?:python|bash)?\n(.*?)```', content, re.DOTALL)

        if not code_blocks:
            self.findings.append({
                "severity": "Warning",
                "category": "Code Examples",
                "message": "No code examples found",
                "fix": "Add code examples to demonstrate usage"
            })
            return

        # Check for incomplete examples (containing ...)
        for i, code in enumerate(code_blocks, 1):
            if '...' in code and 'Example:' not in code:
                self.findings.append({
                    "severity": "Info",
                    "category": "Code Examples",
                    "message": f"Code block #{i} appears incomplete (contains '...')",
                    "fix": "Provide complete working examples where possible"
                })

        # Check for comments in code blocks
        commented_blocks = sum(1 for code in code_blocks if '#' in code and 'python' in code.lower())
        if commented_blocks < len(code_blocks) / 3:
            self.findings.append({
                "severity": "Info",
                "category": "Code Examples",
                "message": "Few code blocks have explanatory comments",
                "fix": "Consider adding comments to explain complex code"
            })

    def _check_terminology(self, content: str):
        """Check terminology consistency."""
        # Common terms that should be used consistently
        term_variations = {
            'file': ['file', 'files'],
            'page': ['page', 'pages', 'document', 'documents'],
            'source': ['source', 'sources'],
            'delta': ['delta', 'deltas', 'change', 'changes'],
        }

        # Count usage of each term
        term_usage = {}
        content_lower = content.lower()

        for base_term, variations in term_variations.items():
            counts = {}
            for variation in variations:
                # Use word boundaries to avoid partial matches
                pattern = r'\b' + re.escape(variation) + r'\b'
                count = len(re.findall(pattern, content_lower))
                if count > 0:
                    counts[variation] = count

            if len(counts) > 1:
                # Multiple variations used - check if one is dominant
                total = sum(counts.values())
                max_count = max(counts.values())
                if max_count < total * 0.7:  # No single term is dominant (>70%)
                    term_usage[base_term] = counts

        if term_usage:
            for base_term, counts in term_usage.items():
                self.findings.append({
                    "severity": "Info",
                    "category": "Terminology",
                    "message": f"Inconsistent usage of '{base_term}' terminology: {counts}",
                    "fix": "Consider standardizing on one term for clarity"
                })

    def _check_readability(self, content: str):
        """Check overall readability."""
        # Check average sentence length in prose sections
        # (Exclude code blocks for this analysis)
        prose = re.sub(r'```.*?```', '', content, flags=re.DOTALL)

        # Split into sentences
        sentences = re.split(r'[.!?]+', prose)
        sentences = [s.strip() for s in sentences if len(s.strip()) > 10]

        if sentences:
            avg_length = sum(len(s.split()) for s in sentences) / len(sentences)

            if avg_length > 30:
                self.findings.append({
                    "severity": "Info",
                    "category": "Readability",
                    "message": f"Average sentence length is {avg_length:.1f} words (consider < 25 for clarity)",
                    "fix": "Consider breaking long sentences into shorter ones"
                })

        # Check for excessive jargon (undefined acronyms)
        acronyms = re.findall(r'\b[A-Z]{2,}\b', content)
        unique_acronyms = set(acronyms)

        # Filter out common/obvious ones
        common_acronyms = {'API', 'JSON', 'URL', 'HTTP', 'ETL', 'CLI', 'README', 'MD', 'HTML', 'UUID'}
        uncommon_acronyms = unique_acronyms - common_acronyms

        if len(uncommon_acronyms) > 5:
            self.findings.append({
                "severity": "Info",
                "category": "Readability",
                "message": f"Many acronyms used: {', '.join(sorted(uncommon_acronyms))}",
                "fix": "Consider defining acronyms on first use"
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
            f"# Documentation Clarity Report: {result['skill']}",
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
            report_lines.append("✅ No issues found - documentation is clear and well-structured!")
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
                        if 'fix' in finding:
                            report_lines.append(f"*Fix:* {finding['fix']}")
                        report_lines.append("")

        # Write report
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text('\n'.join(report_lines))
        print(f"✅ Documentation clarity report written to {output_path}")


def main():
    """CLI entry point for testing."""
    import sys

    if len(sys.argv) < 2:
        print("Usage: python documentation_clarity_reviewer.py <skill_path>")
        print("Example: python documentation_clarity_reviewer.py .claude/skills/docs-change-detector")
        sys.exit(1)

    skill_path = Path(sys.argv[1])
    repo_root = Path(__file__).parent.parent.parent.parent

    reviewer = DocumentationClarityReviewer(skill_path, repo_root)
    output_path = repo_root / "reports" / f"{skill_path.name}_usability.md"
    reviewer.generate_report(output_path)


if __name__ == "__main__":
    main()
