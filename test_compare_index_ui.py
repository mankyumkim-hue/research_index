from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5 import QtCore, QtWidgets

from compare_index import CompareIndexDialog


class CompareIndexUiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def test_kospi_chemical_ma60_twenty_days(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "state.json"
            dialog = CompareIndexDialog(state_path=state_path)
            dialog._confirm_on_close = False
            try:
                items = {
                    dialog.listWidget_index.item(index).data(QtCore.Qt.UserRole): dialog.listWidget_index.item(index)
                    for index in range(dialog.listWidget_index.count())
                }
                items[("KOSPI", "001")].setCheckState(QtCore.Qt.Checked)
                items[("KOSPI", "008")].setCheckState(QtCore.Qt.Checked)
                dialog.checkBox_6.setChecked(True)
                dialog.pushButton_4.click()
                self.app.processEvents()

                curves = dialog.graphs[1].plot_item.listDataItems()
                self.assertEqual(dialog.display_periods[1], 20)
                self.assertEqual(len(curves), 1)
                self.assertEqual(len(curves[0].xData), 20)
                self.assertEqual(float(curves[0].xData[0]), 0.0)
                self.assertEqual(float(curves[0].xData[-1]), 19.0)
                self.assertEqual(float(curves[0].yData[0]), 0.0)
                x_range = dialog.graphs[1].plot_item.viewRange()[0]
                y_range = dialog.graphs[1].plot_item.viewRange()[1]
                self.assertAlmostEqual(x_range[0], 0.0)
                self.assertGreater(x_range[1], 20.0)
                self.assertEqual(dialog.graphs[1].period_axis.display_period, 20)
                self.assertAlmostEqual(y_range[0], -100.0)
                self.assertAlmostEqual(y_range[1], 100.0)
            finally:
                dialog.close()

    def test_all_none_and_saved_state_restore(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "state.json"
            dialog = CompareIndexDialog(state_path=state_path)
            dialog._confirm_on_close = False
            try:
                dialog.check_all_market("KOSPI")
                checked = dialog.checked_records()
                self.assertTrue(checked)
                self.assertTrue(all(record.market == "KOSPI" for record in checked))
                self.assertIn(("KOSPI", "001"), {record.key for record in checked})
                dialog.check_all_market("KOSDAQ")
                checked = dialog.checked_records()
                self.assertIn(("KOSDAQ", "101"), {record.key for record in checked})
                self.assertNotIn(("KOSPI", "001"), {record.key for record in checked})
                self.assertTrue(all(
                    record in checked
                    for record in dialog.records.values()
                    if record.market == "KOSDAQ"
                ))
                dialog.uncheck_all_indexes()
                items = {
                    dialog.listWidget_index.item(index).data(QtCore.Qt.UserRole): dialog.listWidget_index.item(index)
                    for index in range(dialog.listWidget_index.count())
                }
                items[("KOSPI", "001")].setCheckState(QtCore.Qt.Checked)
                items[("KOSPI", "008")].setCheckState(QtCore.Qt.Checked)
                dialog.checkBox_3.setChecked(True)
                dialog.set_display_period(1, 40)
                self.assertTrue(dialog.save_current_state(show_message=False))
                dialog.uncheck_all_indexes()
                self.assertFalse(dialog.checked_records())
            finally:
                dialog.close()

            restored = CompareIndexDialog(state_path=state_path)
            restored._confirm_on_close = False
            try:
                self.assertTrue(restored.checked_records())
                self.assertTrue(restored.checkBox_3.isChecked())
                self.assertEqual(restored.display_periods[1], 40)
            finally:
                restored.close()

    def test_window_is_maximizable_and_charts_scale_with_window(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            dialog = CompareIndexDialog(state_path=Path(directory) / "state.json")
            dialog._confirm_on_close = False
            try:
                self.assertTrue(dialog.windowFlags() & QtCore.Qt.WindowMaximizeButtonHint)
                original_window = dialog.size()
                original_chart = dialog.chartContainer_index_1.geometry()
                dialog.show()
                self.app.processEvents()
                dialog.resize(round(original_window.width() * 0.8), round(original_window.height() * 0.8))
                self.app.processEvents()
                resized_chart = dialog.chartContainer_index_1.geometry()
                self.assertAlmostEqual(resized_chart.width(), original_chart.width() * 0.8, delta=2)
                self.assertAlmostEqual(resized_chart.height(), original_chart.height() * 0.8, delta=2)
            finally:
                dialog.close()


if __name__ == "__main__":
    unittest.main()
