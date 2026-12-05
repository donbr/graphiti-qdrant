#!/usr/bin/env python3
"""Review Team Orchestrator

Coordinates 6 reviewers across 3 tiers to validate skill documentation.

Usage:
    # Review single skill
    python scripts/skills/review_team_orchestrator.py --skill docs-change-detector

    # Review all skills
    python scripts/skills/review_team_orchestrator.py --all

    # Review with specific tier
    python scripts/skills/review_team_orchestrator.py --all --tier 1
"""

import argparse
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Dict

# Import reviewer modules directly
repo_root = Path(__file__).parent.parent.parent
reviewer_dir = repo_root / ".claude" / "skills" / "skill-reviewer"

# Load modules dynamically
import importlib.util

def load_module(module_name, file_path):
    """Load a Python module from a file path."""
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

# Load all reviewer modules
code_validator_mod = load_module("code_validator", reviewer_dir / "code_validator.py")
integration_validator_mod = load_module("integration_validator", reviewer_dir / "integration_validator.py")
architecture_reviewer_mod = load_module("architecture_reviewer", reviewer_dir / "architecture_reviewer.py")
dependency_mapper_mod = load_module("dependency_mapper", reviewer_dir / "dependency_mapper.py")
documentation_clarity_reviewer_mod = load_module("documentation_clarity_reviewer", reviewer_dir / "documentation_clarity_reviewer.py")
end_user_tester_mod = load_module("end_user_tester", reviewer_dir / "end_user_tester.py")

# Extract classes
CodeValidator = code_validator_mod.CodeValidator
IntegrationValidator = integration_validator_mod.IntegrationValidator
ArchitectureReviewer = architecture_reviewer_mod.ArchitectureReviewer
DependencyMapper = dependency_mapper_mod.DependencyMapper
DocumentationClarityReviewer = documentation_clarity_reviewer_mod.DocumentationClarityReviewer
EndUserTester = end_user_tester_mod.EndUserTester


class ReviewTeamOrchestrator:
    """Orchestrates multi-tier skill review process."""

    # All available skills to review
    ALL_SKILLS = [
        "docs-change-detector",
        "docs-incremental-processor",
        "docs-qdrant-sync",
        "docs-pipeline-orchestrator"
    ]

    def __init__(self, repo_root: Path):
        """Initialize orchestrator.

        Args:
            repo_root: Path to repository root
        """
        self.repo_root = repo_root
        self.skills_dir = repo_root / ".claude" / "skills"
        self.reports_dir = repo_root / "reports"
        self.reports_dir.mkdir(parents=True, exist_ok=True)

        self.results = {}  # skill_name -> tier -> reviewer -> result

    def review_skill(self, skill_name: str, tier: int = None):
        """Review a single skill across all tiers (or specific tier).

        Args:
            skill_name: Name of skill directory
            tier: Optional tier to run (1, 2, or 3). If None, run all tiers.
        """
        skill_path = self.skills_dir / skill_name
        if not skill_path.exists():
            print(f"❌ Skill not found: {skill_name}")
            return

        print(f"\n{'='*60}")
        print(f"Reviewing skill: {skill_name}")
        print(f"{'='*60}\n")

        if skill_name not in self.results:
            self.results[skill_name] = {}

        # Tier 1: Correctness
        if tier is None or tier == 1:
            print("🔍 Tier 1: Correctness Validation")
            print("-" * 40)

            self.results[skill_name]["tier1"] = {}

            # Code Validator
            print("  ▸ Running code_validator...")
            code_validator = CodeValidator(skill_path, self.repo_root)
            report_path = self.reports_dir / f"{skill_name}_code_validation.md"
            code_validator.generate_report(report_path)
            self.results[skill_name]["tier1"]["code_validator"] = code_validator.validate()

            # Integration Validator
            print("  ▸ Running integration_validator...")
            integration_validator = IntegrationValidator(skill_path, self.repo_root)
            report_path = self.reports_dir / f"{skill_name}_integration.md"
            integration_validator.generate_report(report_path)
            self.results[skill_name]["tier1"]["integration_validator"] = integration_validator.validate()

            print()

        # Tier 2: Completeness
        if tier is None or tier == 2:
            print("🔍 Tier 2: Completeness Validation")
            print("-" * 40)

            self.results[skill_name]["tier2"] = {}

            # Architecture Reviewer
            print("  ▸ Running architecture_reviewer...")
            arch_reviewer = ArchitectureReviewer(skill_path, self.repo_root)
            report_path = self.reports_dir / f"{skill_name}_architecture.md"
            arch_reviewer.generate_report(report_path)
            self.results[skill_name]["tier2"]["architecture_reviewer"] = arch_reviewer.validate()

            print()

        # Tier 3: Usability
        if tier is None or tier == 3:
            print("🔍 Tier 3: Usability Validation")
            print("-" * 40)

            self.results[skill_name]["tier3"] = {}

            # Documentation Clarity Reviewer
            print("  ▸ Running documentation_clarity_reviewer...")
            clarity_reviewer = DocumentationClarityReviewer(skill_path, self.repo_root)
            report_path = self.reports_dir / f"{skill_name}_usability.md"
            clarity_reviewer.generate_report(report_path)
            self.results[skill_name]["tier3"]["documentation_clarity"] = clarity_reviewer.validate()

            # End User Tester
            print("  ▸ Running end_user_tester...")
            user_tester = EndUserTester(skill_path, self.repo_root)
            report_path = self.reports_dir / f"{skill_name}_first_time_user.md"
            user_tester.generate_report(report_path)
            self.results[skill_name]["tier3"]["end_user_tester"] = user_tester.validate()

            print()

    def review_all_skills(self, tier: int = None):
        """Review all skills.

        Args:
            tier: Optional tier to run (1, 2, or 3). If None, run all tiers.
        """
        for skill_name in self.ALL_SKILLS:
            self.review_skill(skill_name, tier)

        # Run dependency mapper (Tier 2) across all skills
        if tier is None or tier == 2:
            print("🔍 Running dependency_mapper (cross-skill analysis)...")
            print("-" * 40)
            mapper = DependencyMapper(self.skills_dir, self.repo_root)
            report_path = self.reports_dir / "skill_dependency_map.md"
            mapper.generate_report(report_path, self.ALL_SKILLS)
            print()

    def generate_master_report(self):
        """Generate consolidated master report from all review results."""
        report_lines = [
            "# Skill Review Master Report",
            "",
            f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"**Skills Reviewed:** {len(self.results)}",
            "",
            "## Executive Summary",
            ""
        ]

        # Calculate totals
        total_critical = 0
        total_warning = 0
        total_info = 0

        for skill_name, tiers in self.results.items():
            for tier_name, reviewers in tiers.items():
                for reviewer_name, result in reviewers.items():
                    if 'summary' in result:
                        total_critical += result['summary'].get('critical', 0)
                        total_warning += result['summary'].get('warning', 0)
                        total_info += result['summary'].get('info', 0)

        report_lines.extend([
            f"- **Total Critical Issues:** {total_critical}",
            f"- **Total Warnings:** {total_warning}",
            f"- **Total Info Items:** {total_info}",
            "",
            "## Review Matrix",
            "",
            "| Skill | Code | Integration | Architecture | Clarity | User Test |",
            "|-------|------|-------------|--------------|---------|-----------|"
        ])

        # Build review matrix
        for skill_name in sorted(self.results.keys()):
            row = [skill_name]

            # Tier 1
            tier1 = self.results[skill_name].get("tier1", {})
            code_result = tier1.get("code_validator", {}).get("summary", {})
            int_result = tier1.get("integration_validator", {}).get("summary", {})

            # Tier 2
            tier2 = self.results[skill_name].get("tier2", {})
            arch_result = tier2.get("architecture_reviewer", {}).get("summary", {})

            # Tier 3
            tier3 = self.results[skill_name].get("tier3", {})
            clarity_result = tier3.get("documentation_clarity", {}).get("summary", {})
            user_result = tier3.get("end_user_tester", {}).get("summary", {})

            # Format cells
            for result in [code_result, int_result, arch_result, clarity_result, user_result]:
                c = result.get('critical', 0)
                w = result.get('warning', 0)
                i = result.get('info', 0)

                if c > 0:
                    cell = f"🔴 {c}C {w}W {i}I"
                elif w > 0:
                    cell = f"⚠️  {w}W {i}I"
                elif i > 0:
                    cell = f"ℹ️  {i}I"
                else:
                    cell = "✅"

                row.append(cell)

            report_lines.append("| " + " | ".join(row) + " |")

        # Add detailed findings by skill
        report_lines.extend([
            "",
            "## Detailed Findings by Skill",
            ""
        ])

        for skill_name in sorted(self.results.keys()):
            report_lines.extend([
                f"### {skill_name}",
                ""
            ])

            # Collect all critical and warning findings
            critical_findings = []
            warning_findings = []

            for tier_name, reviewers in self.results[skill_name].items():
                for reviewer_name, result in reviewers.items():
                    if 'findings' in result:
                        for finding in result['findings']:
                            if finding['severity'] == 'Critical':
                                critical_findings.append((reviewer_name, finding))
                            elif finding['severity'] == 'Warning':
                                warning_findings.append((reviewer_name, finding))

            if critical_findings:
                report_lines.extend([
                    "#### Critical Issues",
                    ""
                ])
                for reviewer, finding in critical_findings:
                    report_lines.append(f"**[{reviewer}]** {finding.get('category', 'General')}: {finding['message']}")
                    if 'fix' in finding:
                        report_lines.append(f"  *Fix:* {finding['fix']}")
                    report_lines.append("")

            if warning_findings:
                report_lines.extend([
                    "#### Warnings",
                    ""
                ])
                for reviewer, finding in warning_findings[:5]:  # Limit to top 5
                    report_lines.append(f"**[{reviewer}]** {finding.get('category', 'General')}: {finding['message']}")
                    if 'fix' in finding:
                        report_lines.append(f"  *Fix:* {finding['fix']}")
                    report_lines.append("")

                if len(warning_findings) > 5:
                    report_lines.append(f"*...and {len(warning_findings) - 5} more warnings*")
                    report_lines.append("")

            if not critical_findings and not warning_findings:
                report_lines.append("✅ No critical issues or warnings")
                report_lines.append("")

        # Add recommendations section
        report_lines.extend([
            "## Recommendations",
            "",
            "Based on the review findings, here are the top priorities:",
            ""
        ])

        if total_critical > 0:
            report_lines.append(f"1. **Address {total_critical} critical issues** - These require immediate attention")
        if total_warning > 10:
            report_lines.append(f"2. **Review {total_warning} warnings** - Many may indicate documentation gaps")
        if total_info > 20:
            report_lines.append(f"3. **Consider {total_info} informational items** - Opportunities for improvement")

        report_lines.extend([
            "",
            "## Next Steps",
            "",
            "1. Review individual skill reports in `reports/` directory",
            "2. Address critical issues first",
            "3. Use findings to update FIRST_RUN_GUIDE.md and SKILL_INTEGRATION_GUIDE.md",
            "4. Re-run review after fixes to validate improvements",
            "",
            "---",
            "",
            "*Generated by review_team_orchestrator.py*"
        ])

        # Write master report
        output_path = self.reports_dir / "SKILL_REVIEW_MASTER_REPORT.md"
        output_path.write_text('\n'.join(report_lines))

        print("=" * 60)
        print(f"✅ Master report generated: {output_path}")
        print("=" * 60)
        print(f"\nSummary: {total_critical} critical, {total_warning} warnings, {total_info} info items")


def main():
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Orchestrate skill review team",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        "--skill",
        help="Review a single skill (e.g., docs-change-detector)"
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="Review all skills"
    )

    parser.add_argument(
        "--tier",
        type=int,
        choices=[1, 2, 3],
        help="Run only specific tier (1=Correctness, 2=Completeness, 3=Usability)"
    )

    args = parser.parse_args()

    # Validate arguments
    if not args.skill and not args.all:
        parser.print_help()
        sys.exit(1)

    # Find repo root
    repo_root = Path(__file__).parent.parent.parent

    # Create orchestrator
    orchestrator = ReviewTeamOrchestrator(repo_root)

    # Run reviews
    if args.all:
        orchestrator.review_all_skills(tier=args.tier)
    elif args.skill:
        orchestrator.review_skill(args.skill, tier=args.tier)

    # Generate master report
    orchestrator.generate_master_report()


if __name__ == "__main__":
    main()
