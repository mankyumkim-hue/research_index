from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd


INDEX_FILE_PATTERN = re.compile(r"^(KOSPI|KOSDAQ)_(\d+)_(.+)\.csv$", re.IGNORECASE)


@dataclass(frozen=True)
class IndexRecord:
    market: str
    code: str
    name: str
    path: Path

    @property
    def key(self) -> tuple[str, str]:
        return self.market, self.code

    @property
    def display_name(self) -> str:
        return f"[{self.market}] {self.code} {self.name}"


def _read_index_name(path: Path, fallback: str) -> str:
    try:
        with path.open("r", newline="", encoding="utf-8-sig") as file:
            row = next(csv.DictReader(file), None)
    except (OSError, UnicodeError):
        return fallback
    if not row:
        return fallback
    return str(row.get("업종명") or row.get("종목명") or fallback).strip()


def discover_index_records(data_dir: Path) -> list[IndexRecord]:
    records: list[IndexRecord] = []
    for path in data_dir.glob("*.csv"):
        match = INDEX_FILE_PATTERN.match(path.name)
        if not match:
            continue
        market, code, filename_name = match.groups()
        records.append(
            IndexRecord(
                market=market.upper(),
                code=code,
                name=_read_index_name(path, filename_name.replace("_", "/")),
                path=path,
            )
        )
    market_order = {"KOSPI": 0, "KOSDAQ": 1}
    return sorted(records, key=lambda record: (market_order.get(record.market, 9), int(record.code), record.name))


class IndexDataLoader:
    def __init__(self) -> None:
        self._cache: dict[Path, tuple[int, pd.DataFrame]] = {}

    def load(self, record: IndexRecord) -> pd.DataFrame:
        modified_ns = record.path.stat().st_mtime_ns
        cached = self._cache.get(record.path)
        if cached is not None and cached[0] == modified_ns:
            return cached[1]

        columns = ["날짜", *(f"이동평균선{window}" for window in (5, 10, 20, 40, 60, 120))]
        frame = pd.read_csv(record.path, usecols=columns, encoding="utf-8-sig")
        frame["날짜"] = pd.to_datetime(frame["날짜"], errors="coerce")
        frame = frame.dropna(subset=["날짜"]).drop_duplicates("날짜", keep="last").sort_values("날짜")
        for column in columns[1:]:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        self._cache[record.path] = modified_ns, frame
        return frame

    def clear(self) -> None:
        self._cache.clear()


@dataclass(frozen=True)
class StockRecord:
    market: str
    industry_code: str
    ticker: str
    name: str
    path: Path
    latest_return: float | None = None

    @property
    def key(self) -> str:
        return self.ticker

    @property
    def display_name(self) -> str:
        change = "N/A" if self.latest_return is None else f"{self.latest_return:+.2f}%"
        return f"{self.name}  {change}"


def _latest_stock_return(path: Path) -> float | None:
    if not path.exists():
        return None
    try:
        frame = pd.read_csv(path, usecols=["날짜", "종가"], encoding="utf-8-sig")
    except (OSError, ValueError, pd.errors.ParserError):
        return None
    frame["날짜"] = pd.to_datetime(frame["날짜"], errors="coerce")
    frame["종가"] = pd.to_numeric(frame["종가"], errors="coerce")
    closes = frame.dropna(subset=["날짜", "종가"]).sort_values("날짜")["종가"].tail(2)
    if len(closes) < 2 or float(closes.iloc[-2]) == 0:
        return None
    return (float(closes.iloc[-1]) / float(closes.iloc[-2]) - 1.0) * 100.0


def discover_industry_stocks(
    member_path: Path,
    stock_data_dir: Path,
    market: str,
    industry_code: str,
) -> list[StockRecord]:
    if not member_path.exists():
        raise FileNotFoundError(f"업종 구성 종목 파일이 없습니다: {member_path}")
    members = pd.read_csv(member_path, dtype=str, encoding="utf-8-sig").fillna("")
    required = {"시장", "업종코드", "종목코드", "종목명"}
    if not required.issubset(members.columns):
        raise ValueError(f"업종 구성 종목 파일에 필요한 컬럼이 없습니다: {sorted(required)}")
    selected = members[
        members["시장"].str.upper().eq(market.upper())
        & members["업종코드"].str.zfill(3).eq(str(industry_code).zfill(3))
    ]
    records: list[StockRecord] = []
    for row in selected.itertuples(index=False):
        ticker = str(getattr(row, "종목코드")).zfill(6)
        path = stock_data_dir / f"{ticker}.csv"
        records.append(StockRecord(
            market=market.upper(),
            industry_code=str(industry_code).zfill(3),
            ticker=ticker,
            name=str(getattr(row, "종목명")),
            path=path,
            latest_return=_latest_stock_return(path),
        ))
    return sorted(
        records,
        key=lambda record: (
            record.latest_return is None,
            -(record.latest_return or 0.0),
            record.name,
        ),
    )


class StockDataLoader:
    def __init__(self) -> None:
        self._cache: dict[Path, tuple[int, pd.DataFrame]] = {}

    def load(self, record: StockRecord) -> pd.DataFrame:
        if not record.path.exists():
            raise FileNotFoundError(f"종목 CSV가 없습니다: {record.path}")
        modified_ns = record.path.stat().st_mtime_ns
        cached = self._cache.get(record.path)
        if cached is not None and cached[0] == modified_ns:
            return cached[1]
        columns = ["날짜", *(f"이동평균선{window}" for window in (5, 10, 20, 40, 60, 120))]
        frame = pd.read_csv(record.path, usecols=columns, encoding="utf-8-sig")
        frame["날짜"] = pd.to_datetime(frame["날짜"], errors="coerce")
        frame = frame.dropna(subset=["날짜"]).drop_duplicates("날짜", keep="last").sort_values("날짜")
        for column in columns[1:]:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        self._cache[record.path] = modified_ns, frame
        return frame
