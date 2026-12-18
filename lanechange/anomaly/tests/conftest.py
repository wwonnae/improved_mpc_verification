"""이상탐지 테스트 공통: --check 경로는 저장된 iteration에 맞춰 an_config.MPC_FLAGS를 바꾸고 time_limit을 끈다(use_iteration).
테스트끼리 그 상태가 새지 않도록 테스트마다 원래 값으로 되돌린다."""
import pytest

from lanechange.anomaly import config as an_config
from lanechange.improved import config as improved_config


@pytest.fixture(autouse=True)
def _restore_mpc_flags():
    saved = dict(an_config.MPC_FLAGS)
    saved_tl = improved_config.I5_TIME_LIMIT_SEC
    yield
    an_config.MPC_FLAGS = saved
    improved_config.I5_TIME_LIMIT_SEC = saved_tl
