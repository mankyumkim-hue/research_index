from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from data_loader import discover_index_records
from index_analysis import calculate_relative_moving_average


class IndexAnalysisTest(unittest.TestCase):
    def test_relative_series_starts_at_zero_and_uses_requested_period(self) -> None:
        dates = pd.date_range("2026-01-01", periods=30, freq="B")
        sector = pd.DataFrame({"날짜": dates, "이동평균선60": range(100, 130)})
        benchmark = pd.DataFrame({"날짜": dates, "이동평균선60": range(200, 230)})

        result = calculate_relative_moving_average(sector, benchmark, 60, 20, "코스피 화학, 60일")

        self.assertEqual(len(result.dates), 20)
        self.assertEqual(result.values.iloc[0], 0)
        expected_last = ((129 / 110) / (229 / 210) - 1) * 100
        self.assertAlmostEqual(result.values.iloc[-1], expected_last)

    def test_discovery_uses_market_code_and_csv_name(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "KOSPI_008_화학.csv"
            path.write_text("날짜,업종명\n2026-01-01,화학\n", encoding="utf-8-sig")

            records = discover_index_records(Path(directory))

            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].key, ("KOSPI", "008"))
            self.assertEqual(records[0].display_name, "[KOSPI] 008 화학")


if __name__ == "__main__":
    unittest.main()
