from __future__ import annotations

import numpy as np
import pyqtgraph as pg
from pyqtgraph.Qt import QtGui

from index_analysis import RelativeSeries


LINE_COLORS = (
    "#1565c0",
    "#d32f2f",
    "#2e7d32",
    "#7b1fa2",
    "#ef6c00",
    "#00838f",
    "#5d4037",
    "#c2185b",
    "#455a64",
    "#6a1b9a",
)


class PeriodAxisItem(pg.AxisItem):
    def __init__(self) -> None:
        super().__init__(orientation="bottom")
        self.display_period = 20

    def tickStrings(self, values, scale, spacing):
        labels = []
        for value in values:
            if 0 <= value <= self.display_period and abs(value - round(value)) < 1e-6:
                labels.append(str(int(round(value))))
            else:
                labels.append("")
        return labels


class RelativeGraphManager:
    def __init__(self, plot_widget: pg.PlotWidget) -> None:
        self.widget = plot_widget
        self.plot_item = plot_widget.getPlotItem()
        self.period_axis = PeriodAxisItem()
        self.plot_item.setAxisItems({"bottom": self.period_axis})
        self.widget.setBackground("w")
        self.plot_item.showGrid(x=True, y=True, alpha=0.25)
        self.plot_item.setLabel("left", "기준지수 대비 상대성과", units="%")
        self.plot_item.setLabel("bottom", "표시기간(거래일)")
        self.plot_item.setLimits(yMin=-100, yMax=100)
        self.plot_item.setYRange(-100, 100, padding=0)
        self.plot_item.setMouseEnabled(x=False, y=False)

    def set_display_period(self, display_period: int) -> None:
        self.period_axis.display_period = display_period
        label_margin = max(4.0, display_period * 0.25)
        view_max = display_period + label_margin
        self.plot_item.setLimits(xMin=0, xMax=view_max)
        self.plot_item.setXRange(0, view_max, padding=0)

    def draw(self, series_list: list[RelativeSeries], title: str) -> None:
        self.plot_item.clear()
        self.plot_item.setYRange(-100, 100, padding=0)
        self.plot_item.setTitle(title, color="#222222", size="11pt")
        self.plot_item.addLine(y=0, pen=pg.mkPen("#777777", width=1, style=pg.QtCore.Qt.DashLine))
        if not series_list:
            self.show_message("표시할 그래프가 없습니다.", clear=False)
            return

        for index, series in enumerate(series_list):
            y = series.values.to_numpy(dtype=float)
            finite = np.isfinite(y)
            y = y[finite]
            if not len(y):
                continue
            display_period = self.period_axis.display_period
            x = np.arange(display_period - len(y), display_period, dtype=float)
            color = LINE_COLORS[index % len(LINE_COLORS)]
            self.plot_item.plot(x, y, pen=pg.mkPen(color, width=2), connect="finite")
            label = pg.TextItem(series.label, color=color, anchor=(0, 0.5), fill=pg.mkBrush(255, 255, 255, 210))
            font = QtGui.QFont()
            font.setPointSize(7)
            label.setFont(font)
            label.setPos(float(x[-1] + 1), float(y[-1]))
            self.plot_item.addItem(label)

    def show_message(self, message: str, clear: bool = True) -> None:
        if clear:
            self.plot_item.clear()
        text = pg.TextItem(message, color="#555555", anchor=(0.5, 0.5))
        text.setPos(0, 0)
        self.plot_item.addItem(text)
        self.plot_item.setYRange(-100, 100, padding=0)
