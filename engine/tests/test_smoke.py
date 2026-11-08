from pathlib import Path

import als_engine

FIXTURES = Path(__file__).parent / "fixtures"


def test_package_imports():
    assert als_engine is not None


def test_fixtures_present():
    assert (FIXTURES / "base.als").exists()
