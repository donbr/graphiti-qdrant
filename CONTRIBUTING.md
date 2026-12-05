# Contributing Guide

Thank you for your interest in contributing to graphiti-qdrant! This guide will help you get started.

---

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Project Structure](#project-structure)
- [Making Changes](#making-changes)
- [Testing](#testing)
- [Code Style](#code-style)
- [Submitting Changes](#submitting-changes)
- [Adding New Features](#adding-new-features)
- [Questions and Support](#questions-and-support)

---

## Code of Conduct

This project follows the [Contributor Covenant Code of Conduct](https://www.contributor-covenant.org/). By participating, you are expected to uphold this code.

**In short**:
- Be respectful and inclusive
- Welcome newcomers
- Focus on what's best for the community
- Show empathy towards others

---

## Getting Started

### Prerequisites

Before you begin, ensure you have:
- **Python 3.11+** installed
- **uv** package manager ([installation guide](https://github.com/astral-sh/uv))
- **Git** for version control
- **Qdrant Cloud account** (free tier available)
- **OpenAI API key** (optional, for OpenAI-based servers)

### Quick Start

1. **Fork the repository** on GitHub

2. **Clone your fork**:
   ```bash
   git clone https://github.com/YOUR_USERNAME/graphiti-qdrant.git
   cd graphiti-qdrant
   ```

3. **Set up environment**:
   ```bash
   # Install dependencies
   uv sync

   # Copy environment template
   cp .env.example .env

   # Edit .env with your API keys
   # Required: QDRANT_API_URL, QDRANT_API_KEY
   # Optional: OPENAI_API_KEY (for OpenAI-based servers)
   ```

4. **Run tests** to verify setup:
   ```bash
   uv run pytest tests/ -v
   ```

5. **Create a branch** for your changes:
   ```bash
   git checkout -b feature/your-feature-name
   ```

---

## Development Setup

### Environment Configuration

**Required Environment Variables**:
- `QDRANT_API_URL` - Your Qdrant instance URL (e.g., `https://xxxxx.us-west-1-0.aws.cloud.qdrant.io:6333`)
- `QDRANT_API_KEY` - Your Qdrant API key

**Optional Environment Variables**:
- `OPENAI_API_KEY` - OpenAI API key (for `mcp_server.py`, `platform_docs_server.py`)

**Important**: Never commit API keys to the repository. Always use `.env` file (which is gitignored).

### Development Tools

Recommended tools for development:
- **IDE**: VS Code, PyCharm, or similar with Python support
- **Formatter**: `black` or `ruff` for code formatting
- **Linter**: `ruff` for linting
- **Type Checker**: `mypy` for type checking (optional)

---

## Project Structure

```
graphiti-qdrant/
├── mcp_server.py                   # Original MCP server (4,886 docs)
├── platform_docs_server.py         # Latest docs MCP server (7,423 docs, OpenAI)
├── platform_docs_fastembed_server.py  # Latest docs MCP server (7,423 docs, free)
├── run_http_server.py              # HTTP server runner for testing
│
├── scripts/                        # Data pipeline scripts
│   ├── config.py                   # Source configuration
│   ├── models.py                   # Pydantic v2 data models
│   ├── refresh_pipeline.py         # Simple refresh pipeline (recommended)
│   ├── run_pipeline.py             # Incremental pipeline (advanced)
│   └── skills/                     # Pipeline skills
│       ├── download_docs.py
│       ├── process_docs.py
│       └── sync_docs.py
│
├── tests/                          # Test suite
│   ├── test_mcp_server.py          # In-memory MCP server tests (11 tests)
│   ├── test_http_local.py          # HTTP transport tests (7 tests)
│   ├── test_cloud_deployment.py    # Cloud deployment tests
│   ├── test_incremental_pipeline.py  # Incremental pipeline tests
│   └── test_refresh_pipeline.py    # Refresh pipeline tests
│
├── docs/                           # Documentation
│   ├── ARCHITECTURE.md             # System architecture overview
│   ├── MCP_SERVER_SELECTION.md     # Server selection guide
│   ├── PIPELINE_COMPARISON.md      # Pipeline comparison
│   ├── FAQ.md                      # Frequently asked questions
│   └── fastmcp-promotion/          # FastMCP Cloud promotion docs
│
├── data/                           # Data pipeline files (gitignored)
│   ├── raw/                        # Downloaded documentation
│   ├── interim/                    # Intermediate processing
│   └── processed/                  # Final processed data
│
├── .env.example                    # Environment variable template
├── CLAUDE.md                       # Claude Code instructions
├── README.md                       # Project overview
├── CONTRIBUTING.md                 # This file
└── CHANGELOG.md                    # Version history
```

---

## Making Changes

### Branch Naming

Use descriptive branch names:
- **Features**: `feature/add-new-server`
- **Bug Fixes**: `fix/search-timeout`
- **Documentation**: `docs/update-readme`
- **Refactoring**: `refactor/pipeline-structure`

### Commit Messages

Write clear, descriptive commit messages:
- Use imperative mood ("Add feature" not "Added feature")
- Keep first line under 72 characters
- Add detailed description if needed

**Good Examples**:
```
feat: Add FastEmbed support for platform-docs collection

Adds a new MCP server that uses FastEmbed embeddings instead of OpenAI,
eliminating API key requirement and costs.

Closes #42
```

```
fix: Correct document count in mcp_server.py docstring

The collection contains 4,886 documents, not 7,423 as previously stated.
```

**Bad Examples**:
```
updated stuff
```

```
fixed bug
```

---

## Testing

### Running Tests

**All tests**:
```bash
uv run pytest tests/ -v
```

**Specific test file**:
```bash
uv run pytest tests/test_mcp_server.py -v
```

**Single test**:
```bash
uv run pytest tests/test_mcp_server.py::test_search_docs_basic -v
```

**With coverage**:
```bash
uv run pytest tests/ --cov=scripts --cov-report=html
```

### Writing Tests

When adding new features:
1. **Write tests first** (TDD approach recommended)
2. **Test both success and failure cases**
3. **Use descriptive test names**: `test_search_docs_filters_by_source`
4. **Add docstrings** to complex tests

**Example Test**:
```python
import pytest
from scripts.skills.download_docs import download_source

@pytest.mark.asyncio
async def test_download_source_handles_timeout():
    """Test that download_source gracefully handles timeout errors."""
    # Setup
    source_config = {"url": "https://slow-server.example.com", "timeout": 1}

    # Execute
    with pytest.raises(TimeoutError):
        await download_source(source_config)

    # Verify (if applicable)
```

### Test Categories

1. **Unit Tests**: Test individual functions in isolation
2. **Integration Tests**: Test component interactions
3. **End-to-End Tests**: Test full pipeline or workflow

---

## Code Style

### Python Style Guide

Follow [PEP 8](https://peps.python.org/pep-0008/) with these specifics:
- **Line length**: 100 characters (not 79)
- **Indentation**: 4 spaces (no tabs)
- **Quotes**: Double quotes for strings
- **Imports**: Organize with `isort` (stdlib, third-party, local)

### Type Hints

Add type hints to all functions:
```python
def search_docs(query: str, k: int = 5, source: str | None = None) -> list[Document]:
    """Search documentation with optional source filter."""
    ...
```

### Docstrings

Use Google-style docstrings:
```python
def process_page(content: str, source: str) -> dict:
    """Process a documentation page into structured format.

    Args:
        content: Raw page content from llms-full.txt
        source: Documentation source name (e.g., "Anthropic")

    Returns:
        Structured page dictionary with title, content, metadata

    Raises:
        ValueError: If content is empty or malformed
    """
    ...
```

### Pydantic Models

Use Pydantic v2 for all data models:
```python
from pydantic import BaseModel, Field

class DocumentPage(BaseModel):
    """Represents a single documentation page."""
    title: str = Field(..., description="Page title")
    content: str = Field(..., min_length=1)
    source: str
    doc_id: str = Field(..., description="Unique document identifier")

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "title": "Getting Started",
                    "content": "# Getting Started\n\n...",
                    "source": "Anthropic",
                    "doc_id": "anthropic-getting-started"
                }
            ]
        }
    }
```

---

## Submitting Changes

### Pull Request Process

1. **Ensure tests pass**:
   ```bash
   uv run pytest tests/ -v
   ```

2. **Update documentation** if needed:
   - README.md for user-facing changes
   - CLAUDE.md for development guidance
   - Docstrings for code changes

3. **Update CHANGELOG.md** under `[Unreleased]`:
   ```markdown
   ### Added
   - New feature description

   ### Fixed
   - Bug fix description
   ```

4. **Push to your fork**:
   ```bash
   git push origin feature/your-feature-name
   ```

5. **Create Pull Request** on GitHub:
   - Use descriptive title
   - Reference related issues (e.g., "Closes #42")
   - Describe what changed and why
   - Add screenshots for UI changes

### PR Review Process

1. **Automated checks** will run (tests, linting)
2. **Maintainer review** (may request changes)
3. **Approval and merge** (squash merge preferred)

---

## Adding New Features

### Adding a New MCP Server

1. **Create server file** (e.g., `new_server.py`):
   ```python
   from fastmcp import FastMCP
   from langchain_qdrant import QdrantVectorStore

   mcp = FastMCP("new-server-name")

   @mcp.tool()
   def search_docs(query: str, k: int = 5) -> str:
       """Search documentation."""
       # Implementation
       ...

   if __name__ == "__main__":
       mcp.run()
   ```

2. **Add configuration** in `scripts/config.py` if needed

3. **Write tests** in `tests/test_new_server.py`

4. **Update documentation**:
   - Add to `docs/MCP_SERVER_SELECTION.md`
   - Update `CLAUDE.md` and `README.md`

### Adding a New Pipeline Skill

1. **Create skill file** in `scripts/skills/`:
   ```python
   from pydantic import BaseModel
   import logfire

   class SkillInput(BaseModel):
       """Input parameters for skill."""
       param1: str

   class SkillOutput(BaseModel):
       """Output from skill."""
       result: str

   def run_skill(input: SkillInput) -> SkillOutput:
       """Execute skill logic."""
       with logfire.span("skill-execution"):
           # Implementation
           ...
   ```

2. **Integrate into pipeline** (`scripts/refresh_pipeline.py` or `scripts/run_pipeline.py`)

3. **Add tests** in `tests/`

4. **Document in** `docs/ARCHITECTURE.md`

---

## Questions and Support

### Getting Help

**For questions about**:
- **Using the project**: See [FAQ.md](docs/FAQ.md) and [README.md](README.md)
- **Development**: See [CLAUDE.md](CLAUDE.md)
- **Architecture**: See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

**Still stuck?**
- Open a [GitHub Issue](https://github.com/donbr/graphiti-qdrant/issues)
- Tag with `question` label

### Reporting Bugs

**Before reporting**:
1. Check [existing issues](https://github.com/donbr/graphiti-qdrant/issues)
2. Verify it's not a configuration issue (check `.env`)
3. Try with latest code (`git pull`)

**Bug Report Template**:
```markdown
**Describe the bug**
A clear description of what the bug is.

**To Reproduce**
Steps to reproduce:
1. Run command '...'
2. Click on '....'
3. See error

**Expected behavior**
What you expected to happen.

**Actual behavior**
What actually happened.

**Environment**
- OS: [e.g., Ubuntu 22.04, macOS 14.0, Windows 11]
- Python version: [e.g., 3.11.5]
- uv version: [e.g., 0.1.6]

**Logs/Screenshots**
Attach relevant logs or screenshots.
```

### Feature Requests

**Feature Request Template**:
```markdown
**Feature description**
Clear description of the feature.

**Use case**
Why is this feature needed? What problem does it solve?

**Proposed solution**
How would you implement this?

**Alternatives considered**
Other approaches you've thought about.
```

---

## Development Best Practices

### General Guidelines

1. **Keep changes focused** - One feature/fix per PR
2. **Write tests** - Aim for >80% code coverage
3. **Document as you go** - Don't leave documentation for later
4. **Review your own PR** - Check the diff before requesting review
5. **Be responsive** - Respond to review comments promptly

### Performance Considerations

When adding new features:
- **Profile before optimizing** - Don't guess where bottlenecks are
- **Async when appropriate** - Use async for I/O-bound operations
- **Batch operations** - Batch Qdrant operations for better performance
- **Cache when sensible** - But be mindful of memory usage

### Security Considerations

- **Never commit secrets** - Use `.env` file for API keys
- **Validate input** - Use Pydantic models for validation
- **Sanitize user input** - Prevent injection attacks
- **Follow principle of least privilege** - Only request necessary permissions

---

## Release Process

### For Maintainers

1. **Update version** in relevant files
2. **Update CHANGELOG.md**:
   - Move `[Unreleased]` to `[X.Y.Z] - YYYY-MM-DD`
   - Create new `[Unreleased]` section
3. **Create git tag**: `git tag -a vX.Y.Z -m "Release vX.Y.Z"`
4. **Push tag**: `git push origin vX.Y.Z`
5. **Create GitHub Release** with changelog excerpt

---

## Recognition

Contributors will be:
- Listed in release notes
- Mentioned in CHANGELOG.md
- Acknowledged in README.md (for significant contributions)

Thank you for contributing! 🎉

---

## License

By contributing to this project, you agree that your contributions will be licensed under the same license as the project.

---

## Contact

- **GitHub Issues**: https://github.com/donbr/graphiti-qdrant/issues
- **Email**: [Your contact email if public]

---

**Thank you for helping make graphiti-qdrant better!**
