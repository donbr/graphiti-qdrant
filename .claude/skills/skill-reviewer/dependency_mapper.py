"""Dependency Mapper - Tier 2.2 Reviewer

Maps data flow between skills:
- Identifies input/output contracts
- Validates data flow consistency
- Generates dependency graph (Mermaid diagram)
"""

import re
import json
from pathlib import Path
from typing import List, Dict, Set, Tuple


class DependencyMapper:
    """Maps dependencies between skills."""

    def __init__(self, skills_dir: Path, repo_root: Path):
        """Initialize mapper.

        Args:
            skills_dir: Path to .claude/skills directory
            repo_root: Path to repository root
        """
        self.skills_dir = skills_dir
        self.repo_root = repo_root
        self.findings: List[Dict] = []
        self.skill_contracts: Dict[str, Dict] = {}

    def validate(self, skill_names: List[str]) -> Dict:
        """Analyze dependencies across multiple skills.

        Args:
            skill_names: List of skill directory names to analyze

        Returns:
            Dict with findings, contracts, and dependency graph
        """
        # Extract contracts from each skill
        for skill_name in skill_names:
            skill_path = self.skills_dir / skill_name
            contract = self._extract_contract(skill_path)
            if contract:
                self.skill_contracts[skill_name] = contract

        # Analyze dependencies
        self._analyze_data_flow()

        # Generate dependency graph
        graph = self._generate_dependency_graph()

        # Generate summary
        summary = self._generate_summary()

        return {
            "skills_analyzed": len(skill_names),
            "contracts": self.skill_contracts,
            "dependency_graph": graph,
            "findings": self.findings,
            "summary": summary
        }

    def _extract_contract(self, skill_path: Path) -> Dict:
        """Extract input/output contract from a skill's SKILL.md.

        Returns:
            Dict with 'inputs', 'outputs', and 'dependencies'
        """
        skill_md = skill_path / "SKILL.md"
        if not skill_md.exists():
            return {}

        content = skill_md.read_text()

        contract = {
            "inputs": [],
            "outputs": [],
            "dependencies": []
        }

        # Extract inputs (files it reads)
        input_patterns = [
            r'(?:reads?|input|consumes?|requires?)[:\s]+`([a-zA-Z0-9_/.-]+\.(?:json|jsonl|txt))`',
            r'→\s+reads?\s+`([a-zA-Z0-9_/.-]+\.(?:json|jsonl|txt))`',
        ]

        for pattern in input_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            contract["inputs"].extend(matches)

        # Extract outputs (files it writes)
        output_patterns = [
            r'(?:writes?|outputs?|creates?|generates?)[:\s]+`([a-zA-Z0-9_/.-]+\.(?:json|jsonl|md))`',
            r'→\s+`([a-zA-Z0-9_/.-]+\.(?:json|jsonl|md))`',
        ]

        for pattern in output_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            contract["outputs"].extend(matches)

        # Extract dependencies (other skills it mentions)
        for other_skill in ["docs-change-detector", "docs-incremental-processor",
                            "docs-qdrant-sync", "docs-pipeline-orchestrator"]:
            if other_skill in content and other_skill != skill_path.name:
                contract["dependencies"].append(other_skill)

        # Deduplicate
        contract["inputs"] = list(set(contract["inputs"]))
        contract["outputs"] = list(set(contract["outputs"]))
        contract["dependencies"] = list(set(contract["dependencies"]))

        return contract

    def _analyze_data_flow(self):
        """Analyze data flow between skills."""
        # Build output->producer mapping
        output_producers = {}
        for skill_name, contract in self.skill_contracts.items():
            for output_file in contract["outputs"]:
                if output_file in output_producers:
                    self.findings.append({
                        "severity": "Warning",
                        "category": "Data Flow",
                        "message": f"Multiple skills produce the same output: {output_file}",
                        "producers": [output_producers[output_file], skill_name],
                        "fix": "Verify this is intentional or use different output filenames"
                    })
                output_producers[output_file] = skill_name

        # Check if inputs have producers
        for skill_name, contract in self.skill_contracts.items():
            for input_file in contract["inputs"]:
                # Skip template paths
                if '{' in input_file:
                    continue

                producer = output_producers.get(input_file)
                if not producer:
                    # Check if it's an external file (not produced by skills)
                    external_file = self.repo_root / input_file
                    if not external_file.exists():
                        self.findings.append({
                            "severity": "Warning",
                            "category": "Data Flow",
                            "message": f"Skill '{skill_name}' reads '{input_file}' but no skill produces it",
                            "consumer": skill_name,
                            "file": input_file,
                            "fix": "Verify file exists or add producer skill"
                        })

        # Check for orphan outputs (not consumed by any skill)
        all_inputs = set()
        for contract in self.skill_contracts.values():
            all_inputs.update(contract["inputs"])

        for skill_name, contract in self.skill_contracts.items():
            for output_file in contract["outputs"]:
                if output_file not in all_inputs and not output_file.endswith('.md'):
                    self.findings.append({
                        "severity": "Info",
                        "category": "Data Flow",
                        "message": f"Output '{output_file}' from '{skill_name}' is not consumed by any skill",
                        "producer": skill_name,
                        "file": output_file,
                        "fix": "This is OK if it's a final output or used externally"
                    })

    def _generate_dependency_graph(self) -> str:
        """Generate Mermaid dependency graph.

        Returns:
            Mermaid flowchart code
        """
        lines = [
            "```mermaid",
            "graph LR",
            "    %% Skill Dependency Graph",
            ""
        ]

        # Add nodes
        for skill_name in self.skill_contracts.keys():
            # Simplify name for display
            display_name = skill_name.replace("docs-", "").replace("-", " ").title()
            lines.append(f"    {skill_name}[{display_name}]")

        lines.append("")

        # Build dependency edges based on data flow
        output_producers = {}
        for skill_name, contract in self.skill_contracts.items():
            for output_file in contract["outputs"]:
                output_producers[output_file] = skill_name

        edges = set()
        for skill_name, contract in self.skill_contracts.items():
            for input_file in contract["inputs"]:
                producer = output_producers.get(input_file)
                if producer and producer != skill_name:
                    # producer -> consumer
                    edge = (producer, skill_name, input_file)
                    edges.add(edge)

        # Add edges to diagram
        for producer, consumer, data_file in sorted(edges):
            # Extract filename for label
            filename = Path(data_file).name
            lines.append(f"    {producer} -->|{filename}| {consumer}")

        lines.append("```")
        return '\n'.join(lines)

    def _generate_summary(self) -> Dict[str, int]:
        """Generate summary statistics."""
        summary = {"critical": 0, "warning": 0, "info": 0}
        for finding in self.findings:
            severity = finding["severity"].lower()
            if severity in summary:
                summary[severity] += 1
        return summary

    def generate_report(self, output_path: Path, skill_names: List[str]):
        """Generate consolidated dependency map report.

        Args:
            output_path: Path to write report
            skill_names: List of skill names analyzed
        """
        result = self.validate(skill_names)

        report_lines = [
            "# Skill Dependency Map",
            "",
            f"**Generated:** {Path(__file__).name}",
            f"**Skills Analyzed:** {result['skills_analyzed']}",
            "",
            "## Summary",
            "",
            f"- **Critical Issues:** {result['summary']['critical']}",
            f"- **Warnings:** {result['summary']['warning']}",
            f"- **Info:** {result['summary']['info']}",
            "",
            "## Dependency Graph",
            "",
            result['dependency_graph'],
            "",
            "## Skill Contracts",
            ""
        ]

        # Document each skill's contract
        for skill_name, contract in result['contracts'].items():
            report_lines.extend([
                f"### {skill_name}",
                "",
                "**Inputs:**",
                ""
            ])

            if contract['inputs']:
                for input_file in contract['inputs']:
                    report_lines.append(f"- `{input_file}`")
            else:
                report_lines.append("- *None documented*")

            report_lines.extend([
                "",
                "**Outputs:**",
                ""
            ])

            if contract['outputs']:
                for output_file in contract['outputs']:
                    report_lines.append(f"- `{output_file}`")
            else:
                report_lines.append("- *None documented*")

            report_lines.extend([
                "",
                "**Dependencies:**",
                ""
            ])

            if contract['dependencies']:
                for dep in contract['dependencies']:
                    report_lines.append(f"- {dep}")
            else:
                report_lines.append("- *None documented*")

            report_lines.append("")

        # Add findings
        if result['findings']:
            report_lines.extend([
                "## Data Flow Issues",
                ""
            ])

            for severity in ["Critical", "Warning", "Info"]:
                severity_findings = [f for f in result['findings'] if f['severity'] == severity]
                if severity_findings:
                    report_lines.extend([
                        f"### {severity}",
                        ""
                    ])
                    for finding in severity_findings:
                        report_lines.append(f"**{finding.get('category', 'General')}:** {finding['message']}")
                        if 'producers' in finding:
                            report_lines.append(f"*Producers:* {', '.join(finding['producers'])}")
                        if 'consumer' in finding:
                            report_lines.append(f"*Consumer:* {finding['consumer']}")
                        if 'producer' in finding:
                            report_lines.append(f"*Producer:* {finding['producer']}")
                        if 'file' in finding:
                            report_lines.append(f"*File:* `{finding['file']}`")
                        if 'fix' in finding:
                            report_lines.append(f"*Fix:* {finding['fix']}")
                        report_lines.append("")

        # Write report
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text('\n'.join(report_lines))
        print(f"✅ Dependency map written to {output_path}")


def main():
    """CLI entry point for testing."""
    import sys

    skills_to_analyze = [
        "docs-change-detector",
        "docs-incremental-processor",
        "docs-qdrant-sync",
        "docs-pipeline-orchestrator"
    ]

    repo_root = Path(__file__).parent.parent.parent.parent
    skills_dir = repo_root / ".claude" / "skills"

    mapper = DependencyMapper(skills_dir, repo_root)
    output_path = repo_root / "reports" / "skill_dependency_map.md"
    mapper.generate_report(output_path, skills_to_analyze)


if __name__ == "__main__":
    main()
