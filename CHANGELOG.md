# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Removed (2026-12-05)
- Stale material (still available in git history): `docs/archive/migration-nov-2024/`, `docs/fastmcp-promotion/`, `docs/publication/`, `docs/PR_PUBLICATION_PLAN.md`, committed `reports/` output.
- One-off audits and personal setup material: `docs/VALIDATION_REPORT.md`, `docs/SECURITY_AUDIT_REPORT.md`, `docs/WHERE_ARE_MCP_CONFIGS.md`, `NEXT_STEPS.md`, `scripts/langchain-qdrant-notes.md`, `scripts/fix_all_qdrant_configs.sh`, `scripts/add_to_claude_code*.sh` (docs now show the equivalent `claude mcp add` command).
- The unwired `skill-reviewer` modules and `scripts/skills/review_team_orchestrator.py`; `reports/` is now gitignored. The first-run-guide generator treats the review report as optional.

### Architecture (2026-12-05)

- Extract deterministic AST facts, diagrams, and source discrepancies without importing application code.
- Check generated evidence in CI and document the five-PR publication procedure.

### Quality evidence (2026-12-05)

- Version historical corpus counts in a dated baseline with `--baseline` overrides.
- Sample all paginated points reproducibly, fail empty samples, and assess successful freshness separately per collection in UTC.
- Treat cross-model overlap as diagnostic and verify MCP responses offline, including errors and fallback filtering.

### Uploader (2026-12-05)

- Select OpenAI or FastEmbed, validate collection vectors before initialization (also in dry runs), and skip hidden files/directories.
- Preserve existing collection names and data; record the selected model in upload manifests.

### Publication reliability and documentation (2026-12-05)

- Require fresh manifests, usable-source isolation, deletion synchronization, and original delta preservation.
- Preserve successful operational state on errors and keep state files local.
- Publish documentation generation/review tools, archived migration notes, guides, and historical reports.

### Added
- State-of-the-art 2026 refresh pipeline with Pydantic v2 and Logfire observability
- FastEmbed-based MCP server (`platform_docs_fastembed_server.py`) - free, no API key required
- Comprehensive architecture documentation (ARCHITECTURE.md, MCP_SERVER_SELECTION.md, PIPELINE_COMPARISON.md)
- Repository governance files (CHANGELOG.md, CONTRIBUTING.md)
- FAQ documentation for common troubleshooting scenarios
- Detailed cost analysis and performance comparison for pipelines

### Changed
- Simplified pipeline architecture: 4,628 → 1,200 LOC (73% reduction) in refresh pipeline
- Updated to FastMCP 2.14.0+ with improved tool definitions
- Migrated to Pydantic v2 for all data models
- Reorganized test files into `tests/` directory
- Consolidated duplicate documentation (removed QUICK_START.md, MCP_SETUP.md duplicates)
- Improved documentation organization and discoverability

### Deprecated
- Incremental pipeline (still functional but refresh pipeline now recommended for most users)
- Repository Analyzer framework (removed from codebase)
- Legacy migration documentation (archived to `docs/archive/migration-nov-2024/`)

### Removed
- Orphaned placeholder files (`main.py`, `.archive/` directory)
- Duplicate documentation files in `docs/` directory
- Repository Analyzer components (`ra_orchestrators/`, `ra_agents/`, `ra_tools/`)
- Temporal workflow implementation (moved to separate `lifesciences-temporal` repository)

### Fixed
- Document counts in MCP server docstrings (mcp_server.py: corrected to 4,886 docs)
- Broken references to removed Repository Analyzer components
- .gitignore updated to prevent re-adding removed components

---

## [2.0.0] - 2025-02-01

### Added
- Platform-docs server with 7,423 documentation pages (latest snapshot)
- FastEmbed collection support (platform-docs-fastembed)
- Incremental pipeline with 95%+ cost savings
- HTTP header-based change detection (ETag, Last-Modified)
- Page-level SHA-256 delta tracking
- Snapshot-based rollback for disaster recovery
- Complete audit trail in append-only log
- Pydantic AI integration with Temporal
- BioGRID MCP tools for life sciences research

### Changed
- Upgraded to FastMCP 2.0 framework
- Migration from project-scope to user-scope MCP configuration
- Enhanced test suite (18 tests, 100% passing)

---

## [1.0.0] - 2024-12-01

### Added
- Three MCP servers for different use cases
  - `mcp_server.py` - Original server (llms-full-silver collection)
  - `platform_docs_server.py` - Latest docs with OpenAI embeddings
  - `platform_docs_fastembed_server.py` - Free FastEmbed embeddings
- Data pipeline for documentation processing
  - Download stage (async parallel downloads)
  - Split stage (3 parsing patterns: URL, Header-Only, Multi-Level)
  - Upload stage (batch Qdrant sync)
- FastMCP Cloud deployment at https://qdrant-docs.fastmcp.app/mcp
- Comprehensive test suite
  - In-memory tests (11 tests)
  - HTTP transport tests (7 tests)
  - Cloud deployment tests
- Documentation sources:
  - Anthropic, LangChain, Prefect, FastMCP, McpProtocol, PydanticAI, Zep, Temporal
- Environment variable management with `.env` support
- MCP setup scripts for project and global configuration

### Technical Details
- Python 3.11+ with `uv` dependency management
- OpenAI text-embedding-3-small (1536d) embeddings
- FastEmbed BAAI/bge-small-en-v1.5 (384d) embeddings
- Qdrant vector store with gRPC support
- LangChain integration for document processing

---

## [0.1.0] - 2024-11-01 - Initial Release

### Added
- Basic MCP server implementation
- Initial documentation pipeline
- Qdrant Cloud integration
- OpenAI embeddings support
- Basic test coverage

---

## Migration Notes

### Migrating from 1.x to 2.x

**Breaking Changes**:
- MCP configuration moved from project scope to user scope (`~/.claude.json`)
- Incremental pipeline introduces new state files in `data/pipeline_state/`
- Pydantic models upgraded to v2 (validation syntax changes)

**Migration Steps**:
1. Update MCP configuration in `~/.claude.json` (remove from `claude_mcp.json`)
2. Re-run data pipeline to create new collections if needed
3. Update any custom scripts to use Pydantic v2 syntax
4. Review new environment variables in `.env.example`

---

## Versioning Strategy

This project uses [Semantic Versioning](https://semver.org/):
- **MAJOR** version: Incompatible API changes (e.g., MCP server interface changes)
- **MINOR** version: Backwards-compatible functionality additions (e.g., new MCP server)
- **PATCH** version: Backwards-compatible bug fixes

---

## Release Frequency

- **Major releases**: As needed for breaking changes (rare)
- **Minor releases**: Monthly or when significant features added
- **Patch releases**: As needed for bug fixes

---

## How to Report Issues

Found a bug or have a feature request?

1. Check [existing issues](https://github.com/donbr/graphiti-qdrant/issues)
2. Create a new issue with:
   - Clear description
   - Steps to reproduce (for bugs)
   - Expected vs actual behavior
   - Environment details (OS, Python version, uv version)

---

## Contributors

Special thanks to all contributors who have helped improve this project!

---

## Links

- [Repository](https://github.com/donbr/graphiti-qdrant)
- [Documentation](README.md)
- [Contributing Guide](CONTRIBUTING.md)
- [FastMCP Cloud](https://qdrant-docs.fastmcp.app/mcp)

---

**Note**: Dates and version numbers are examples. Actual releases will follow semantic versioning based on feature additions and breaking changes.
