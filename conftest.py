"""Keep ordinary verification offline, including during module collection."""
from pathlib import Path
import pytest

LIVE_MODULES = {'test_cloud_deployment.py', 'test_http_local.py', 'test_mcp_server.py'}


def pytest_addoption(parser):
    parser.addoption('--live', action='store_true', help='Enable network integration tests')


def pytest_ignore_collect(collection_path, config):
    return not config.getoption('--live') and Path(collection_path).name in LIVE_MODULES


def pytest_collection_modifyitems(config, items):
    if not config.getoption('--live'):
        for item in items:
            if 'live' in item.keywords:
                item.add_marker(pytest.mark.skip(reason='Requires --live'))
