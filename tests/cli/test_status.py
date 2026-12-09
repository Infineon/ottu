"""Tests for the exit statuses of ``ottu run``."""

import pytest
from ottu.cli import status
from ottu.test import TestResult

PASS, FAIL, ERROR, UNVERIFIED = (
    TestResult.PASS,
    TestResult.FAIL,
    TestResult.ERROR,
    TestResult.UNVERIFIED,
)


def test_the_statuses_are_the_documented_numbers():
    assert (
        status.SUCCESS,
        status.TESTS_FAILED,
        status.COULD_NOT_RUN,
        status.INTERNAL_ERROR,
    ) == (0, 1, 2, 70)


@pytest.mark.parametrize(
    ("results", "suites_errored", "expected"),
    [
        ((), False, status.SUCCESS),
        ((PASS,), False, status.SUCCESS),
        ((PASS, UNVERIFIED), False, status.SUCCESS),
        ((UNVERIFIED,), False, status.SUCCESS),
        ((PASS, FAIL), False, status.TESTS_FAILED),
        ((FAIL,), False, status.TESTS_FAILED),
        ((PASS, ERROR), False, status.COULD_NOT_RUN),
        ((), True, status.COULD_NOT_RUN),
        ((PASS,), True, status.COULD_NOT_RUN),
        ((FAIL, ERROR), False, status.TESTS_FAILED),
        ((FAIL,), True, status.TESTS_FAILED),
        ((FAIL, ERROR), True, status.TESTS_FAILED),
    ],
)
def test_run_status_ranks_a_failed_test_above_everything_else(
    results, suites_errored, expected
):
    assert status.run_status(results, suites_errored) == expected
