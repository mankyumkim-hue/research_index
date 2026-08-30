# Research Index

키움 OpenAPI+로 수집한 코스피·코스닥 업종지수 및 개별 종목 CSV를 이용해
기준지수 대비 상대 이동평균선을 비교하는 PyQt5 애플리케이션입니다.

## 실행 환경

- 64비트 Python 3.11 권장
- PyQt5
- pyqtgraph
- pandas / NumPy

```powershell
python -m pip install -r requirements.txt
python compare_index.py
```

데이터 경로는 `config.py`에서 설정합니다. CSV 데이터 자체는 저장소에 포함하지 않습니다.

