import pytest

import services.ensemble as ensemble_module
from schemas.weather import DailyForecast, SourceForecast


def _sf(name: str, daily: list[dict]) -> SourceForecast:
    return SourceForecast(
        source=name,
        daily=[DailyForecast.parse_obj(d) for d in daily],
    )


def test_mad_empty_and_single():
    assert ensemble_module._mad([]) == 0.0
    assert ensemble_module._mad([5.0]) == 0.0


def test_mad_basic():
    assert ensemble_module._mad([1.0, 2.0, 3.0]) == 1.0


def test_robust_weighted_mean_empty_and_single():
    assert ensemble_module._robust_weighted_mean([]) == 0.0
    assert ensemble_module._robust_weighted_mean([7.0]) == 7.0


def test_robust_weighted_mean_all_equal_returns_arithmetic_mean():
    assert ensemble_module._robust_weighted_mean([2.0, 2.0, 2.0]) == 2.0


def test_robust_weighted_mean_downweights_outlier():
    vals = [10.0, 11.0, 12.0, 100.0]
    r = ensemble_module._robust_weighted_mean(vals)
    assert 10.0 <= r < 20.0


@pytest.mark.asyncio
async def test_build_ensemble_empty_when_no_dates():
    sources = [
        _sf("a", []),
        _sf("b", []),
    ]
    out = await ensemble_module.build_ensemble(sources, days=3)
    assert out == []


@pytest.mark.asyncio
async def test_build_ensemble_basic_two_days():
    s1 = _sf(
        "s1",
        [
            {"date": "2025-01-01", "temp_min": 0.0, "temp_max": 5.0, "precipitation_sum": 1.0},
            {"date": "2025-01-02", "temp_min": 1.0, "temp_max": 6.0, "precipitation_sum": 2.0},
        ],
    )
    s2 = _sf(
        "s2",
        [
            {"date": "2025-01-01", "temp_min": 2.0, "temp_max": 7.0, "precipitation_sum": 3.0},
            {"date": "2025-01-02", "temp_min": 3.0, "temp_max": 8.0, "precipitation_sum": 4.0},
        ],
    )

    out = await ensemble_module.build_ensemble([s1, s2], days=2)
    assert [d.date for d in out] == ["2025-01-01", "2025-01-02"]

    d1 = out[0]
    assert d1.temp_min == pytest.approx(1.0)
    assert d1.temp_max == pytest.approx(6.0)
    assert d1.precipitation_sum == pytest.approx(2.0)


@pytest.mark.asyncio
async def test_build_ensemble_respects_days_limit():
    s1 = _sf(
        "s1",
        [
            {"date": "2025-01-01", "temp_min": 0.0, "temp_max": 5.0, "precipitation_sum": 1.0},
            {"date": "2025-01-02", "temp_min": 1.0, "temp_max": 6.0, "precipitation_sum": 2.0},
        ],
    )
    s2 = _sf(
        "s2",
        [
            {"date": "2025-01-01", "temp_min": 2.0, "temp_max": 7.0, "precipitation_sum": 3.0},
            {"date": "2025-01-02", "temp_min": 3.0, "temp_max": 8.0, "precipitation_sum": 4.0},
        ],
    )
    out = await ensemble_module.build_ensemble([s1, s2], days=1)
    assert len(out) == 1
    assert out[0].date == "2025-01-01"


@pytest.mark.asyncio
async def test_build_ensemble_day_can_be_computed_from_single_matching_source():
    s1 = _sf(
        "s1",
        [
            {"date": "2025-01-01", "temp_min": 0.0, "temp_max": 5.0, "precipitation_sum": 1.0},
            {"date": "2025-01-02", "temp_min": 1.0, "temp_max": 6.0, "precipitation_sum": 2.0},
        ],
    )
    s2 = _sf(
        "s2",
        [
            {"date": "2025-01-01", "temp_min": 2.0, "temp_max": 7.0, "precipitation_sum": 3.0},
            {"date": "2025-01-99", "temp_min": 999.0, "temp_max": 999.0, "precipitation_sum": 999.0},
        ],
    )
    s3 = _sf(
        "s3",
        [
            {"date": "2025-01-01", "temp_min": 1.0, "temp_max": 6.0, "precipitation_sum": 2.0},
            {"date": "2025-01-99", "temp_min": 888.0, "temp_max": 888.0, "precipitation_sum": 888.0},
        ],
    )

    out = await ensemble_module.build_ensemble([s1, s2, s3], days=2)
    assert [d.date for d in out] == ["2025-01-01", "2025-01-02"]

    d2 = out[1]
    assert d2.temp_min == pytest.approx(1.0)
    assert d2.temp_max == pytest.approx(6.0)
    assert d2.precipitation_sum == pytest.approx(2.0)


@pytest.mark.asyncio
async def test_build_ensemble_uses_first_source_dates_and_requires_matching_date_position():
    s1 = _sf(
        "s1",
        [
            {"date": "2025-01-01", "temp_min": 0.0, "temp_max": 10.0, "precipitation_sum": 1.0},
        ],
    )
    s2 = _sf(
        "s2",
        [
            {"date": "2025-01-99", "temp_min": 100.0, "temp_max": 100.0, "precipitation_sum": 100.0},
        ],
    )

    out = await ensemble_module.build_ensemble([s1, s2], days=1)
    assert len(out) == 1
    assert out[0].temp_min == pytest.approx(0.0)
    assert out[0].temp_max == pytest.approx(10.0)
    assert out[0].precipitation_sum == pytest.approx(1.0)


@pytest.mark.asyncio
async def test_build_ensemble_robust_downweights_outlier_source():
    s1 = _sf(
        "s1",
        [{"date": "2025-01-01", "temp_min": 10.0, "temp_max": 10.0, "precipitation_sum": 10.0}],
    )
    s2 = _sf(
        "s2",
        [{"date": "2025-01-01", "temp_min": 12.0, "temp_max": 12.0, "precipitation_sum": 12.0}],
    )
    s3 = _sf(
        "s3",
        [{"date": "2025-01-01", "temp_min": 100.0, "temp_max": 100.0, "precipitation_sum": 100.0}],
    )

    out = await ensemble_module.build_ensemble([s1, s2, s3], days=1)
    assert len(out) == 1
    d = out[0]
    assert 10.0 <= d.temp_min < 20.0
    assert 10.0 <= d.temp_max < 20.0
    assert 10.0 <= d.precipitation_sum < 20.0