from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
UI_PATH = BASE_DIR / "compare_index.ui"
STATE_PATH = BASE_DIR / "compare_index_state.json"
INDEX_DATA_DIR = Path(r"D:\coding\data\kiwoom_market_industry_index_csv_adjusted")
STOCK_DATA_DIR = Path(r"D:\coding\data\stocks_csv_adjusted")
INDUSTRY_MEMBER_PATH = Path(
    r"D:\coding\data\meta_market_industry_index\kiwoom_official_industry_members.csv"
)

DISPLAY_PERIODS = (5, 10, 20, 40, 60, 120)
MOVING_AVERAGE_WINDOWS = (5, 10, 20, 40, 60, 120)
BENCHMARK_KEYS = {("KOSPI", "001"), ("KOSDAQ", "101")}
