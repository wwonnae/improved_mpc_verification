"""이상탐지 테스트 공통: --check 경로는 저장된 iteration에 맞춰 an_config.MPC_FLAGS를 바꾼다(use_iteration).
테스트끼리 그 상태가 새지 않도록 테스트마다 원래 값으로 되돌린다."""
import pytest

from lanechange.anomaly import config as an_config


@pytest.fixture(autouse=True)
def _restore_mpc_flags():
    saved = dict(an_config.MPC_FLAGS)
    yield
    an_config.MPC_FLAGS = saved
