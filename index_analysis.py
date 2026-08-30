from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class RelativeSeries:
    dates: pd.Series
    values: pd.Series
    label: str
    moving_average_window: int


def calculate_relative_moving_average(
    sector: pd.DataFrame,
    benchmark: pd.DataFrame,
    moving_average_window: int,
    display_period: int,
    label: str,
) -> RelativeSeries:
    column = f"이동평균선{moving_average_window}"
    if column not in sector.columns or column not in benchmark.columns:
        raise ValueError(f"필요한 컬럼이 없습니다: {column}")

    merged = sector[["날짜", column]].merge(
        benchmark[["날짜", column]],
        on="날짜",
        how="inner",
        suffixes=("_업종", "_기준"),
    )
    sector_column = f"{column}_업종"
    benchmark_column = f"{column}_기준"
    merged = merged.dropna(subset=[sector_column, benchmark_column])
    merged = merged[(merged[sector_column] != 0) & (merged[benchmark_column] != 0)]
    merged = merged.sort_values("날짜").tail(display_period).reset_index(drop=True)
    if merged.empty:
        raise ValueError("공통 거래일의 이동평균선 데이터가 없습니다.")

    sector_base = float(merged.loc[0, sector_column])
    benchmark_base = float(merged.loc[0, benchmark_column])
    values = (
        (merged[sector_column] / sector_base)
        / (merged[benchmark_column] / benchmark_base)
        - 1.0
    ) * 100.0
    values.iloc[0] = 0.0
    return RelativeSeries(
        dates=merged["날짜"],
        values=values,
        label=label,
        moving_average_window=moving_average_window,
    )

