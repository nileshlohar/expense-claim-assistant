import pytest

from app.backend.claims_store import Database
from app.backend.policy_engine import PolicyEngine
from app.backend.tools import ToolRegistry

TODAY_ISO = "2026-12-05"   # pinned by pytest.ini (CLAIMBOT_TODAY)


@pytest.fixture
def engine():
    return PolicyEngine()


@pytest.fixture
def tools():
    return ToolRegistry(db=Database(":memory:"))


class Chat:
    """Test helper: one conversation against a fresh in-memory ClaimBot."""

    def __init__(self, manager=None, employee="E1001", session=None):
        from app.factory import build_manager
        self.m = manager or build_manager(":memory:")
        self.employee, self.session, self.log = employee, session, []

    def say(self, text):
        res = self.m.handle(self.session, text, employee_id=self.employee)
        self.session, self.employee = res.session_id, None      # employee id is only sent on the first turn
        self.log.append((text, res.reply))
        self.res = res
        return res.reply

    @property
    def state(self):
        return self.res.state


@pytest.fixture
def chat():
    return Chat()
