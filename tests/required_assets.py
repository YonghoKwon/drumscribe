import pytest


def require_asset(path):
    if not path.exists():
        pytest.skip(f'Required local asset missing: {path}')
