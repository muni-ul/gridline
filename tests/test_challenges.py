import pytest

from gridline.challenges import TASKS, check, solution, starter
from gridline.circuit import Design


@pytest.mark.parametrize("task", TASKS)
def test_challenge(task):
    assert not check(task, starter(task))[0]
    d = Design.load(solution(task).dump())
    passed, detail = check(task, d)
    assert passed, detail
    d.wires.clear()
    assert not check(task, d)[0]
