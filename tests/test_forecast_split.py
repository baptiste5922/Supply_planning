from __future__ import annotations

import pandas as pd
import pytest

from supply_planning.forecasting.split import rolling_origin_splits

WEEKLY_CALENDAR = pd.date_range("2026-01-05", periods=30, freq="W-MON")


def test_default_fixture_size_produces_five_splits():
    splits = rolling_origin_splits(WEEKLY_CALENDAR)
    assert len(splits) == 5


def test_train_window_grows_by_step_each_fold():
    splits = rolling_origin_splits(WEEKLY_CALENDAR)
    train_lengths = [len(split.train_weeks) for split in splits]
    assert train_lengths == [13, 14, 15, 16, 17]


def test_test_window_always_equals_horizon():
    splits = rolling_origin_splits(WEEKLY_CALENDAR, horizon=13)
    assert all(len(split.test_weeks) == 13 for split in splits)


def test_no_leakage_train_and_test_are_disjoint_and_ordered():
    splits = rolling_origin_splits(WEEKLY_CALENDAR)
    for split in splits:
        assert set(split.train_weeks).isdisjoint(split.test_weeks)
        assert max(split.train_weeks) < min(split.test_weeks)
        assert split.origin_week == max(split.train_weeks)


def test_test_windows_advance_chronologically_across_folds():
    splits = rolling_origin_splits(WEEKLY_CALENDAR)
    first_test_starts = [split.test_weeks[0] for split in splits]
    assert first_test_starts == sorted(first_test_starts)
    assert len(set(first_test_starts)) == len(first_test_starts)


def test_not_enough_weeks_returns_empty_list_not_an_error():
    short_calendar = WEEKLY_CALENDAR[:10]
    assert rolling_origin_splits(short_calendar, horizon=13, min_train_weeks=13) == []


def test_unsorted_weeks_raise():
    shuffled = pd.DatetimeIndex(list(WEEKLY_CALENDAR[::-1]))
    with pytest.raises(ValueError, match="sorted"):
        rolling_origin_splits(shuffled)


def test_duplicate_weeks_raise():
    with_duplicate = pd.DatetimeIndex(list(WEEKLY_CALENDAR) + [WEEKLY_CALENDAR[0]])
    with pytest.raises(ValueError, match="duplicates"):
        rolling_origin_splits(with_duplicate)


def test_non_positive_horizon_raises():
    with pytest.raises(ValueError, match="horizon"):
        rolling_origin_splits(WEEKLY_CALENDAR, horizon=0)
