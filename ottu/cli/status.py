"""Exit statuses of ottu."""

from collections.abc import Collection

from ottu.test import TestResult

SUCCESS = 0
TESTS_FAILED = 1
COULD_NOT_RUN = 2
"""Invalid input, configuration or devices, or a test that could not be run."""
INTERNAL_ERROR = 70
"""A bug in ottu: an exception that nothing handled (``EX_SOFTWARE``)."""


def run_status(results: Collection[TestResult], suites_errored: bool = False) -> int:
    """Return the exit status of a run from the results of its tests.

    A failed test wins over everything else, so that a real failure is never
    hidden behind a problem of the bench. A test that errored, or a suite that
    could not start, means that ottu could not run the tests properly. Passed
    and unverified tests, and skipped suites, do not fail a run.
    """
    if TestResult.FAIL in results:
        return TESTS_FAILED
    if TestResult.ERROR in results or suites_errored:
        return COULD_NOT_RUN
    return SUCCESS
