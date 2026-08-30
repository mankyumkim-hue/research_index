from __future__ import annotations

import sys
from base64 import b64decode, b64encode
from pathlib import Path

from PyQt5 import QtCore, QtWidgets, uic

from config import (
    BENCHMARK_KEYS,
    DISPLAY_PERIODS,
    INDEX_DATA_DIR,
    INDUSTRY_MEMBER_PATH,
    MOVING_AVERAGE_WINDOWS,
    STATE_PATH,
    STOCK_DATA_DIR,
    UI_PATH,
)
from data_loader import (
    IndexDataLoader,
    IndexRecord,
    StockDataLoader,
    StockRecord,
    discover_index_records,
    discover_industry_stocks,
)
from graph_manager import RelativeGraphManager
from index_analysis import calculate_relative_moving_average
from state_store import load_state, save_state


class CompareIndexDialog(QtWidgets.QDialog):
    def __init__(self, state_path: Path = STATE_PATH) -> None:
        super().__init__()
        uic.loadUi(str(UI_PATH), self)
        self.setWindowTitle("코스피·코스닥 업종지수 상대 비교")
        self.setWindowFlags(
            self.windowFlags()
            | QtCore.Qt.WindowMinimizeButtonHint
            | QtCore.Qt.WindowMaximizeButtonHint
            | QtCore.Qt.WindowCloseButtonHint
        )
        self.setSizeGripEnabled(True)
        self.setMinimumSize(900, 620)
        self._design_size = QtCore.QSize(self.width(), self.height())
        self._design_geometries = {
            widget: QtCore.QRect(widget.geometry())
            for widget in self.findChildren(
                QtWidgets.QWidget,
                options=QtCore.Qt.FindDirectChildrenOnly,
            )
        }
        self.loader = IndexDataLoader()
        self.stock_loader = StockDataLoader()
        self.records: dict[tuple[str, str], IndexRecord] = {}
        self.stock_records: dict[str, StockRecord] = {}
        self.loaded_industry_key: tuple[str, str] | None = None
        self.state_path = state_path
        self._confirm_on_close = True
        self._updating_items = False
        self.display_periods = {1: 20, 2: 20, 3: 20, 4: 20}
        self.graphs = {
            1: RelativeGraphManager(self.plotWidget_index_1),
            2: RelativeGraphManager(self.plotWidget_index_2),
            3: RelativeGraphManager(self.plotWidget_individual_1),
            4: RelativeGraphManager(self.plotWidget_individual_2),
        }
        self.ma_checkboxes = self._moving_average_checkboxes()
        self.individual_ma_checkboxes = self._individual_moving_average_checkboxes()
        self._configure_period_buttons()
        self._populate_index_list()
        self._connect_signals()
        self.restore_saved_state()
        self.redraw_all()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not hasattr(self, "_design_geometries") or self._design_size.isEmpty():
            return
        scale_x = self.width() / self._design_size.width()
        scale_y = self.height() / self._design_size.height()
        for widget, original in self._design_geometries.items():
            widget.setGeometry(
                round(original.x() * scale_x),
                round(original.y() * scale_y),
                max(1, round(original.width() * scale_x)),
                max(1, round(original.height() * scale_y)),
            )

    def _moving_average_checkboxes(self) -> dict[int, QtWidgets.QCheckBox]:
        checkboxes = [self.checkBox, self.checkBox_2, self.checkBox_3, self.checkBox_4, self.checkBox_5, self.checkBox_6]
        result: dict[int, QtWidgets.QCheckBox] = {}
        for checkbox in checkboxes:
            window = int(checkbox.text().replace("일", "").strip())
            if window in MOVING_AVERAGE_WINDOWS:
                result[window] = checkbox
        return result

    def _individual_moving_average_checkboxes(self) -> dict[int, QtWidgets.QCheckBox]:
        checkboxes = [
            self.checkBox_7, self.checkBox_8, self.checkBox_9,
            self.checkBox_10, self.checkBox_11, self.checkBox_12,
        ]
        result: dict[int, QtWidgets.QCheckBox] = {}
        for checkbox in checkboxes:
            window = int(checkbox.text().replace("일", "").strip())
            if window in MOVING_AVERAGE_WINDOWS:
                result[window] = checkbox
        return result

    def _configure_period_buttons(self) -> None:
        groups = {
            1: [self.pushButton_2, self.pushButton_3, self.pushButton_4, self.pushButton_5, self.pushButton_6, self.pushButton_7],
            2: [self.pushButton_10, self.pushButton_9, self.pushButton_13, self.pushButton_11, self.pushButton_12, self.pushButton_8],
            3: [self.pushButton_17, self.pushButton_15, self.pushButton_25, self.pushButton_19, self.pushButton_22, self.pushButton_21],
            4: [self.pushButton_23, self.pushButton_18, self.pushButton_24, self.pushButton_20, self.pushButton_14, self.pushButton_16],
        }
        self.period_button_groups: dict[int, QtWidgets.QButtonGroup] = {}
        for graph_number, buttons in groups.items():
            group = QtWidgets.QButtonGroup(self)
            group.setExclusive(True)
            for button in buttons:
                period = int(button.text())
                button.setCheckable(True)
                group.addButton(button, period)
                if period == self.display_periods[graph_number]:
                    button.setChecked(True)
            group.idClicked.connect(lambda period, number=graph_number: self.set_display_period(number, period))
            self.period_button_groups[graph_number] = group

    def _populate_index_list(self) -> None:
        records = discover_index_records(INDEX_DATA_DIR)
        self.listWidget_index.blockSignals(True)
        self.listWidget_index.clear()
        self.records.clear()
        for record in records:
            item = QtWidgets.QListWidgetItem(record.display_name)
            item.setFlags(item.flags() | QtCore.Qt.ItemIsUserCheckable)
            item.setCheckState(QtCore.Qt.Unchecked)
            item.setData(QtCore.Qt.UserRole, record.key)
            item.setToolTip(str(record.path))
            self.listWidget_index.addItem(item)
            self.records[record.key] = record
        self.listWidget_index.blockSignals(False)

    def _connect_signals(self) -> None:
        self.listWidget_index.itemChanged.connect(self.on_index_item_changed)
        self.listWidget_individual.itemChanged.connect(self.on_individual_item_changed)
        for checkbox in self.ma_checkboxes.values():
            checkbox.stateChanged.connect(self.redraw_index_graphs)
        for checkbox in self.individual_ma_checkboxes.values():
            checkbox.stateChanged.connect(self.redraw_individual_graphs)
        self.pushButton_check.clicked.connect(self.populate_individual_list)
        self.pushButton_Save.clicked.connect(self.save_current_state)
        self.pushButton_all_kospi.clicked.connect(lambda: self.check_all_market("KOSPI"))
        self.pushButton_all_kosdaq.clicked.connect(lambda: self.check_all_market("KOSDAQ"))
        self.pushButton_none.clicked.connect(self.uncheck_all_indexes)

    def check_all_market(self, market: str) -> None:
        benchmark_to_clear = ("KOSDAQ", "101") if market == "KOSPI" else ("KOSPI", "001")
        self._updating_items = True
        self.listWidget_index.blockSignals(True)
        try:
            for index in range(self.listWidget_index.count()):
                item = self.listWidget_index.item(index)
                key = item.data(QtCore.Qt.UserRole)
                if key == benchmark_to_clear:
                    item.setCheckState(QtCore.Qt.Unchecked)
                elif key and key[0] == market:
                    item.setCheckState(QtCore.Qt.Checked)
        finally:
            self.listWidget_index.blockSignals(False)
            self._updating_items = False
        self.redraw_all()

    def uncheck_all_indexes(self) -> None:
        self._updating_items = True
        self.listWidget_index.blockSignals(True)
        try:
            for index in range(self.listWidget_index.count()):
                self.listWidget_index.item(index).setCheckState(QtCore.Qt.Unchecked)
        finally:
            self.listWidget_index.blockSignals(False)
            self._updating_items = False
        self.redraw_all()

    def current_state(self) -> dict[str, object]:
        checked_indexes = [list(record.key) for record in self.checked_records()]
        checked_individuals = [
            self.listWidget_individual.item(index).data(QtCore.Qt.UserRole)
            for index in range(self.listWidget_individual.count())
            if self.listWidget_individual.item(index).checkState() == QtCore.Qt.Checked
        ]
        return {
            "version": 2,
            "checked_indexes": checked_indexes,
            "checked_individuals": checked_individuals,
            "moving_average_windows": self.selected_windows(),
            "individual_moving_average_windows": self.selected_individual_windows(),
            "loaded_industry_key": list(self.loaded_industry_key) if self.loaded_industry_key else None,
            "display_periods": {str(number): period for number, period in self.display_periods.items()},
            "window_geometry": b64encode(bytes(self.saveGeometry())).decode("ascii"),
        }

    def save_current_state(self, _checked: bool = False, show_message: bool = True) -> bool:
        try:
            save_state(self.state_path, self.current_state())
        except OSError as exc:
            if show_message:
                QtWidgets.QMessageBox.critical(self, "저장 실패", str(exc))
            return False
        if show_message:
            QtWidgets.QMessageBox.information(self, "저장 완료", "현재 상태를 저장했습니다.")
        return True

    def restore_saved_state(self) -> None:
        state = load_state(self.state_path)
        if not state:
            return
        checked_keys = {
            tuple(value)
            for value in state.get("checked_indexes", [])
            if isinstance(value, list) and len(value) == 2
        }
        selected_windows = {
            int(value)
            for value in state.get("moving_average_windows", [])
            if str(value).isdigit()
        }
        individual_windows = {
            int(value)
            for value in state.get("individual_moving_average_windows", [])
            if str(value).isdigit()
        }
        periods = state.get("display_periods", {})

        self._updating_items = True
        self.listWidget_index.blockSignals(True)
        try:
            for index in range(self.listWidget_index.count()):
                item = self.listWidget_index.item(index)
                state_value = QtCore.Qt.Checked if item.data(QtCore.Qt.UserRole) in checked_keys else QtCore.Qt.Unchecked
                item.setCheckState(state_value)
            for window, checkbox in self.ma_checkboxes.items():
                checkbox.setChecked(window in selected_windows)
            for window, checkbox in self.individual_ma_checkboxes.items():
                checkbox.setChecked(window in individual_windows)
            for graph_number in (1, 2, 3, 4):
                value = int(periods.get(str(graph_number), self.display_periods[graph_number]))
                if value in DISPLAY_PERIODS:
                    self.display_periods[graph_number] = value
                    button = self.period_button_groups[graph_number].button(value)
                    if button is not None:
                        button.setChecked(True)
        finally:
            self.listWidget_index.blockSignals(False)
            self._updating_items = False

        loaded_key = state.get("loaded_industry_key")
        if isinstance(loaded_key, list) and len(loaded_key) == 2:
            key = (str(loaded_key[0]), str(loaded_key[1]))
            record = self.records.get(key)
            if record is not None and key not in BENCHMARK_KEYS:
                self._load_industry_stocks(record, set(map(str, state.get("checked_individuals", []))))

        geometry = state.get("window_geometry")
        if isinstance(geometry, str) and geometry:
            try:
                self.restoreGeometry(QtCore.QByteArray(b64decode(geometry)))
            except (ValueError, TypeError):
                pass

    def closeEvent(self, event) -> None:
        if not self._confirm_on_close:
            event.accept()
            return
        answer = QtWidgets.QMessageBox.question(
            self,
            "상태 저장",
            "현재 상태를 저장하고 종료하시겠습니까?",
            QtWidgets.QMessageBox.Ok | QtWidgets.QMessageBox.No | QtWidgets.QMessageBox.Cancel,
            QtWidgets.QMessageBox.Ok,
        )
        if answer == QtWidgets.QMessageBox.Cancel:
            event.ignore()
        elif answer == QtWidgets.QMessageBox.Ok:
            if self.save_current_state(show_message=False):
                event.accept()
            else:
                event.ignore()
        else:
            event.accept()

    def set_display_period(self, graph_number: int, period: int) -> None:
        if period not in DISPLAY_PERIODS:
            return
        self.display_periods[graph_number] = period
        if graph_number in (1, 2):
            self.redraw_graph(graph_number)
        else:
            self.redraw_individual_graph(graph_number)

    def on_index_item_changed(self, changed_item: QtWidgets.QListWidgetItem) -> None:
        if self._updating_items:
            return
        changed_key = changed_item.data(QtCore.Qt.UserRole)
        if changed_key in BENCHMARK_KEYS and changed_item.checkState() == QtCore.Qt.Checked:
            self._updating_items = True
            try:
                for index in range(self.listWidget_index.count()):
                    item = self.listWidget_index.item(index)
                    key = item.data(QtCore.Qt.UserRole)
                    if key in BENCHMARK_KEYS and key != changed_key:
                        item.setCheckState(QtCore.Qt.Unchecked)
            finally:
                self._updating_items = False
        self.redraw_all()

    def on_individual_item_changed(self, _changed_item: QtWidgets.QListWidgetItem) -> None:
        if not self._updating_items:
            self.redraw_individual_graphs()

    def populate_individual_list(self) -> None:
        sectors = [record for record in self.checked_records() if record.key not in BENCHMARK_KEYS]
        if len(sectors) != 1:
            QtWidgets.QMessageBox.warning(self, "선택 확인", "1개만 체크해 주세요")
            return
        self._load_industry_stocks(sectors[0])
        self.redraw_individual_graphs()

    def _load_industry_stocks(self, sector: IndexRecord, checked_tickers: set[str] | None = None) -> None:
        try:
            records = discover_industry_stocks(
                INDUSTRY_MEMBER_PATH,
                STOCK_DATA_DIR,
                sector.market,
                sector.code,
            )
        except (OSError, ValueError) as exc:
            QtWidgets.QMessageBox.warning(self, "종목 조회 실패", str(exc))
            return
        checked_tickers = checked_tickers or set()
        self._updating_items = True
        self.listWidget_individual.blockSignals(True)
        try:
            self.listWidget_individual.clear()
            self.stock_records = {record.ticker: record for record in records}
            self.loaded_industry_key = sector.key
            for record in records:
                item = QtWidgets.QListWidgetItem(record.display_name)
                item.setFlags(item.flags() | QtCore.Qt.ItemIsUserCheckable)
                item.setCheckState(QtCore.Qt.Checked if record.ticker in checked_tickers else QtCore.Qt.Unchecked)
                item.setData(QtCore.Qt.UserRole, record.ticker)
                item.setToolTip(f"{record.ticker} · {record.path}")
                self.listWidget_individual.addItem(item)
        finally:
            self.listWidget_individual.blockSignals(False)
            self._updating_items = False

    def checked_records(self) -> list[IndexRecord]:
        checked: list[IndexRecord] = []
        for index in range(self.listWidget_index.count()):
            item = self.listWidget_index.item(index)
            if item.checkState() != QtCore.Qt.Checked:
                continue
            record = self.records.get(item.data(QtCore.Qt.UserRole))
            if record is not None:
                checked.append(record)
        return checked

    def selected_benchmark(self) -> IndexRecord | None:
        return next((record for record in self.checked_records() if record.key in BENCHMARK_KEYS), None)

    def selected_windows(self) -> list[int]:
        return sorted(window for window, checkbox in self.ma_checkboxes.items() if checkbox.isChecked())

    def selected_individual_windows(self) -> list[int]:
        return sorted(
            window for window, checkbox in self.individual_ma_checkboxes.items()
            if checkbox.isChecked()
        )

    def checked_stocks(self) -> list[StockRecord]:
        records: list[StockRecord] = []
        for index in range(self.listWidget_individual.count()):
            item = self.listWidget_individual.item(index)
            if item.checkState() == QtCore.Qt.Checked:
                record = self.stock_records.get(str(item.data(QtCore.Qt.UserRole)))
                if record is not None:
                    records.append(record)
        return records

    def redraw_all(self, *_args) -> None:
        self.redraw_index_graphs()
        self.redraw_individual_graphs()

    def redraw_index_graphs(self, *_args) -> None:
        self.redraw_graph(1)
        self.redraw_graph(2)

    def redraw_individual_graphs(self, *_args) -> None:
        self.redraw_individual_graph(3)
        self.redraw_individual_graph(4)

    def redraw_graph(self, graph_number: int) -> None:
        graph = self.graphs[graph_number]
        benchmark = self.selected_benchmark()
        windows = self.selected_windows()
        sectors = [record for record in self.checked_records() if record.key not in BENCHMARK_KEYS]
        period = self.display_periods[graph_number]
        graph.set_display_period(period)
        if benchmark is None:
            graph.show_message("001 종합(KOSPI) 또는 101 종합(KOSDAQ)을 체크하세요.")
            return
        if not sectors:
            graph.show_message("비교할 업종지수를 체크하세요.")
            return
        if not windows:
            graph.show_message("표시할 이동평균선을 체크하세요.")
            return

        try:
            benchmark_frame = self.loader.load(benchmark)
            benchmark_label = "코스피" if benchmark.key == ("KOSPI", "001") else "코스닥"
            series_list = []
            for sector in sectors:
                sector_frame = self.loader.load(sector)
                for window in windows:
                    series_list.append(calculate_relative_moving_average(
                        sector_frame,
                        benchmark_frame,
                        moving_average_window=window,
                        display_period=period,
                        label=f"{benchmark_label} {sector.name}, {window}일",
                    ))
            graph.draw(series_list, f"{benchmark_label} 대비 상대 이동평균선 · 최근 {period}거래일")
        except (OSError, ValueError, KeyError) as exc:
            graph.show_message(f"그래프 생성 실패: {exc}")

    def redraw_individual_graph(self, graph_number: int) -> None:
        graph = self.graphs[graph_number]
        period = self.display_periods[graph_number]
        graph.set_display_period(period)
        benchmark = self.selected_benchmark()
        stocks = self.checked_stocks()
        windows = self.selected_individual_windows()
        if benchmark is None:
            graph.show_message("001 종합(KOSPI) 또는 101 종합(KOSDAQ)을 체크하세요.")
            return
        if not stocks:
            graph.show_message("비교할 개별 종목을 체크하세요.")
            return
        if not windows:
            graph.show_message("표시할 이동평균선을 체크하세요.")
            return
        try:
            benchmark_frame = self.loader.load(benchmark)
            benchmark_label = "코스피" if benchmark.key == ("KOSPI", "001") else "코스닥"
            series_list = []
            for stock in stocks:
                stock_frame = self.stock_loader.load(stock)
                for window in windows:
                    series_list.append(calculate_relative_moving_average(
                        stock_frame,
                        benchmark_frame,
                        moving_average_window=window,
                        display_period=period,
                        label=f"{benchmark_label} {stock.name}, {window}일",
                    ))
            graph.draw(series_list, f"{benchmark_label} 대비 개별 종목 상대 이동평균선 · 최근 {period}거래일")
        except (OSError, ValueError, KeyError) as exc:
            graph.show_message(f"그래프 생성 실패: {exc}")


def main() -> int:
    app = QtWidgets.QApplication(sys.argv)
    dialog = CompareIndexDialog()
    dialog.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
