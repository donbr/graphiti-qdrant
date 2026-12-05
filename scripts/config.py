"""
Configuration and logging setup for documentation refresh pipeline.

Provides logfire-based structured logging and source configuration.
"""

import logfire
from pathlib import Path

# Initialize logfire (local logging only, no cloud)
logfire.configure(
    service_name="docs-refresh-pipeline",
    send_to_logfire=False,  # Keep it simple - no cloud dependency
    console=logfire.ConsoleOptions(verbose=True, colors="auto")
)


def log_phase_start(phase: str, **kwargs):
    """Log start of pipeline phase with context"""
    logfire.info(f"Starting {phase}", phase=phase, **kwargs)


def log_phase_complete(phase: str, duration: float, **kwargs):
    """Log completion of pipeline phase"""
    logfire.info(f"Completed {phase}", phase=phase, duration_seconds=duration, **kwargs)


def log_error(phase: str, error: Exception, **kwargs):
    """Log error with structured context"""
    logfire.error(f"Failed {phase}", phase=phase, error=str(error), **kwargs)


def log_progress(message: str, current: int, total: int, **kwargs):
    """Log progress updates"""
    logfire.info(message, current=current, total=total,
                 percent=round(current/total*100, 1), **kwargs)


# Documentation sources (13 total)
SOURCES = {
    'Cursor': ('https://docs.cursor.com/llms.txt', 'https://docs.cursor.com/llms-full.txt'),
    'PydanticAI': ('https://ai.pydantic.dev/llms.txt', 'https://ai.pydantic.dev/llms-full.txt'),
    'McpProtocol': ('https://modelcontextprotocol.io/llms.txt', 'https://modelcontextprotocol.io/llms-full.txt'),
    'FastMCP': ('https://gofastmcp.com/llms.txt', 'https://gofastmcp.com/llms-full.txt'),
    'LangChain': ('https://docs.langchain.com/llms.txt', 'https://docs.langchain.com/llms-full.txt'),
    'Prefect': ('https://docs.prefect.io/llms.txt', 'https://docs.prefect.io/llms-full.txt'),
    'Anthropic': ('https://platform.claude.com/llms.txt', 'https://platform.claude.com/llms-full.txt'),
    'OpenAI': ('https://cdn.openai.com/API/docs/txt/llms.txt', 'https://cdn.openai.com/API/docs/txt/llms-full.txt'),
    'Vue': ('https://vuejs.org/llms.txt', 'https://vuejs.org/llms-full.txt'),
    'Supabase': ('https://supabase.com/docs/llms.txt', 'https://supabase.com/docs/llms-full.txt'),
    'Zep': ('https://help.getzep.com/llms.txt', 'https://help.getzep.com/llms-full.txt'),
    'Temporal': ('https://docs.temporal.io/llms.txt', 'https://docs.temporal.io/llms-full.txt'),
    'GoogleADK': ('https://google.github.io/adk-docs/llms.txt', 'https://google.github.io/adk-docs/llms-full.txt'),
}

# Pattern types for each source
SOURCE_PATTERNS = {
    'Cursor': 'with_url',
    'PydanticAI': 'header_only',
    'McpProtocol': 'with_url',
    'FastMCP': 'with_url',
    'LangChain': 'with_url',
    'Prefect': 'with_url',
    'Anthropic': 'with_url',
    'OpenAI': 'with_url',
    'Vue': 'with_url',
    'Supabase': 'with_url',
    'Zep': 'header_only',
    'Temporal': 'multi_level',
    'GoogleADK': 'header_only',
}
