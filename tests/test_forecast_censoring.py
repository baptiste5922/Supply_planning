from __future__ import annotations

import pandas as pd

from supply_planning.forecasting.censoring import (
    find_censored_weeks_without_comparator,
    reconstruct_censored_weeks,
)

# All four dates below are real ISO week 1 Mondays (verified: 2021-01-04,
# 2022-01-03, 2023-01-02, 2024-01-01 are all `isocalendar().week == 1`).
# 2021-01-11 is ISO week 2 - a deliberate "wrong week" distractor.
_WEEK1_2021 = pd.Timestamp("2021-01-04")
_WEEK1_2022 = pd.Timestamp("2022-01-03")
_WEEK1_2023 = pd.Timestamp("2023-01-02")
_WEEK1_2024 = pd.Timestamp("2024-01-01")
_WEEK2_2021 = pd.Timestamp("2021-01-11")


def test_reconstruct_replaces_censored_week_with_median_of_other_years_same_iso_week():
    index = [_WEEK1_2021, _WEEK1_2022, _WEEK1_2023, _WEEK2_2021]
    series = pd.Series([2.0, 10.0, 14.0, 99.0], index=index)
    was_stocked_out = pd.Series([True, False, False, False], index=index)

    corrected = reconstruct_censored_weeks(series, was_stocked_out)

    assert (
        corrected.loc[_WEEK1_2021] == 12.0
    )  # median(10.0, 14.0) - the other ISO-week-1 years only
    assert corrected.loc[_WEEK1_2022] == 10.0  # non-censored weeks are never touched
    assert corrected.loc[_WEEK1_2023] == 14.0
    assert (
        corrected.loc[_WEEK2_2021] == 99.0
    )  # different ISO week - never a comparator, never touched


def test_reconstruct_excludes_other_censored_weeks_from_the_comparator_set():
    index = [_WEEK1_2021, _WEEK1_2022, _WEEK1_2023, _WEEK1_2024]
    series = pd.Series([2.0, 3.0, 14.0, 16.0], index=index)
    was_stocked_out = pd.Series([True, True, False, False], index=index)

    corrected = reconstruct_censored_weeks(series, was_stocked_out)

    # both censored weeks must be corrected from the same comparator set
    # (14.0, 16.0) - a censored week's own understated value must never
    # leak into another censored week's reconstruction.
    assert corrected.loc[_WEEK1_2021] == 15.0
    assert corrected.loc[_WEEK1_2022] == 15.0


def test_reconstruct_keeps_raw_value_when_no_comparator_exists():
    index = [_WEEK1_2021, _WEEK2_2021]
    series = pd.Series([2.0, 99.0], index=index)
    was_stocked_out = pd.Series([True, False], index=index)

    corrected = reconstruct_censored_weeks(series, was_stocked_out)

    assert corrected.loc[_WEEK1_2021] == 2.0  # no other ISO-week-1 observation to borrow from


def test_reconstruct_is_a_no_op_when_nothing_is_censored():
    index = [_WEEK1_2021, _WEEK1_2022]
    series = pd.Series([2.0, 10.0], index=index)
    was_stocked_out = pd.Series([False, False], index=index)

    corrected = reconstruct_censored_weeks(series, was_stocked_out)

    pd.testing.assert_series_equal(corrected, series)


def test_reconstruct_defaults_a_week_missing_from_was_stocked_out_to_not_censored():
    index = [_WEEK1_2021, _WEEK1_2022]
    series = pd.Series([2.0, 10.0], index=index)
    was_stocked_out = pd.Series([True], index=[_WEEK1_2021])  # _WEEK1_2022 absent, not recorded

    corrected = reconstruct_censored_weeks(series, was_stocked_out)

    assert corrected.loc[_WEEK1_2022] == 10.0  # treated as non-censored, used as a comparator
    assert corrected.loc[_WEEK1_2021] == 10.0  # its only available comparator


def test_find_censored_weeks_without_comparator_matches_the_fallback_case():
    index = [_WEEK1_2021, _WEEK2_2021]
    series = pd.Series([2.0, 99.0], index=index)
    was_stocked_out = pd.Series([True, False], index=index)

    without_comparator = find_censored_weeks_without_comparator(series, was_stocked_out)

    assert list(without_comparator) == [_WEEK1_2021]


def test_find_censored_weeks_without_comparator_is_empty_when_a_comparator_exists():
    index = [_WEEK1_2021, _WEEK1_2022]
    series = pd.Series([2.0, 10.0], index=index)
    was_stocked_out = pd.Series([True, False], index=index)

    without_comparator = find_censored_weeks_without_comparator(series, was_stocked_out)

    assert len(without_comparator) == 0
