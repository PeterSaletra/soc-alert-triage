"""Shared fixtures."""
import pytest

from synth import FEATS, make_flows


@pytest.fixture
def flows():
    return make_flows()


@pytest.fixture
def feats():
    return list(FEATS)
