import sys
import json
import os
import numpy as np
import pandas as pd
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTableView, QPushButton, QLabel, QDoubleSpinBox,
    QSpinBox, QFileDialog, QMenu, QMessageBox, QProgressBar, QLineEdit, QGroupBox, QScrollArea,
    QStackedWidget
)
from PyQt5.QtCore import Qt, QAbstractTableModel, QModelIndex, QThread, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QPen

# --- 配置常量 ---
CACHE_FILE = "scanner_config_cache.json"
GRID_SIZE = 201  # 0 to 200 counts as 201 points


# --- 预置值配置（全局，供 GridModel 和界面共用）---
PRESETS = [
    {"name": "增加", "value": 40, "bg": QColor("#EF9A9A"), "fg": QColor("#B71C1C")},
    {"name": "一般", "value": 26, "bg": QColor("#A5D6A7"), "fg": QColor("#1B5E20")},
    {"name": "减少", "value": 13, "bg": QColor("#90CAF9"), "fg": QColor("#0D47A1")},
]


# --- 数据模型 ---
class GridModel(QAbstractTableModel):
    def __init__(self, data=None):
        super().__init__()
        self._data = data if data is not None else np.zeros((GRID_SIZE, GRID_SIZE), dtype=int)
        self.presets = PRESETS
        self.hide_text = False

    def rowCount(self, parent=QModelIndex()):
        return GRID_SIZE

    def columnCount(self, parent=QModelIndex()):
        return GRID_SIZE

    def _get_preset_for_val(self, val):
        if val <= 0:
            return None
        for p in self.presets:
            if p["value"] == val:
                return p
        normal_val = self.presets[1]["value"]
        if val > normal_val:
            return self.presets[0]
        elif val < normal_val:
            return self.presets[2]
        return self.presets[1]

    def data(self, index, role=Qt.DisplayRole):
        val = int(self._data[index.row(), index.column()])
        if role == Qt.DisplayRole or role == Qt.EditRole:
            if self.hide_text:
                return ""
            return str(val) if val > 0 else ""
        elif role == Qt.BackgroundRole:
            p = self._get_preset_for_val(val)
            return p["bg"] if p else None
        elif role == Qt.ForegroundRole:
            p = self._get_preset_for_val(val)
            return p["fg"] if p else None
        return None

    def setData(self, index, value, role=Qt.EditRole):
        if role == Qt.EditRole:
            try:
                val = int(value)
                self._data[index.row(), index.column()] = np.clip(val, 0, 50)
                self.dataChanged.emit(index, index)
                return True
            except ValueError:
                return False
        return False

    def flags(self, index):
        return Qt.ItemIsSelectable | Qt.ItemIsEnabled | Qt.ItemIsEditable

    def headerData(self, section, orientation, role):
        if role == Qt.DisplayRole:
            # ★ 调换：纵向(Vertical)=X轴，横向(Horizontal)=Y轴
            if orientation == Qt.Horizontal:
                return f"Y{section}"
            else:
                return f"X{section}"
        return None


# --- 热力图控件 ---
class HeatmapWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._data = None
        self.setMinimumSize(200, 200)
        self.setStyleSheet("background-color: black;")

    def set_data(self, data):
        self._data = data.copy()
        self.update()

    def _get_color(self, val):
        if val <= 0:
            return QColor(20, 20, 20)
        high_val = PRESETS[0]["value"]
        low_val  = PRESETS[2]["value"]
        if val >= high_val:
            return PRESETS[0]["bg"]
        elif val <= low_val:
            return PRESETS[2]["bg"]
        else:
            return PRESETS[1]["bg"]

    def paintEvent(self, event):
        if self._data is None:
            painter = QPainter(self)
            painter.fillRect(self.rect(), QColor(20, 20, 20))
            painter.setPen(QColor(100, 100, 100))
            painter.drawText(self.rect(), Qt.AlignCenter, "暂无数据")
            return

        painter = QPainter(self)
        w, h = self.width(), self.height()
        nrows, ncols = self._data.shape
        cell_w = w / ncols
        cell_h = h / nrows

        painter.fillRect(self.rect(), QColor(20, 20, 20))

        for r in range(nrows):
            for c in range(ncols):
                val = int(self._data[r, c])
                color = self._get_color(val)
                x = int(c * cell_w)
                y = int(r * cell_h)
                pw = max(1, int((c + 1) * cell_w) - x)
                ph = max(1, int((r + 1) * cell_h) - y)
                painter.fillRect(x, y, pw, ph, color)


# --- 示波器风格预览控件 ---
class OscilloscopeWidget(QWidget):
    def __init__(self, title="", parent=None):
        super().__init__(parent)
        self.title = title
        self.waveform = []
        self.setMinimumHeight(120)
        self.setStyleSheet("background-color: black;")

    def set_waveform(self, data):
        if len(data) == 0:
            self.waveform = []
            self.update()
            return
        mn, mx = data.min(), data.max()
        if mx == mn:
            self.waveform = [0.0] * len(data)
        else:
            self.waveform = ((data - mn) / (mx - mn) * 2 - 1).tolist()
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w // 2, h // 2

        painter.fillRect(self.rect(), QColor(0, 0, 0))

        pen_grid = QPen(QColor(60, 60, 60))
        pen_grid.setStyle(Qt.DashLine)
        pen_grid.setWidth(1)
        painter.setPen(pen_grid)
        for i in range(1, 4):
            y = h * i // 4
            painter.drawLine(0, y, w, y)
        for i in range(1, 6):
            x = w * i // 6
            painter.drawLine(x, 0, x, h)

        pen_center = QPen(QColor(100, 100, 100))
        pen_center.setWidth(1)
        painter.setPen(pen_center)
        painter.drawLine(0, cy, w, cy)
        painter.drawLine(cx, 0, cx, h)

        painter.setPen(QColor(180, 180, 180))
        painter.drawText(6, 14, self.title)

        if len(self.waveform) < 2:
            painter.setPen(QColor(100, 100, 100))
            painter.drawText(w // 2 - 40, h // 2 + 5, "无数据")
            return

        pen_wave = QPen(QColor(255, 220, 0))
        pen_wave.setWidth(1)
        painter.setPen(pen_wave)

        data = self.waveform
        n = len(data)
        step = max(1, n // w)
        sampled = data[::step][:w]

        margin = 8
        draw_h = h - margin * 2

        points = []
        for i, val in enumerate(sampled):
            px = int(i * w / len(sampled))
            py = int(margin + (1 - (val + 1) / 2) * draw_h)
            points.append((px, py))

        for i in range(len(points) - 1):
            painter.drawLine(points[i][0], points[i][1], points[i + 1][0], points[i + 1][1])


# --- 核心计算函数 ---
def compute_trajectory(grid_data, params):
    rows, cols = np.where(grid_data > 0)
    if len(rows) == 0:
        return np.array([]), np.array([])

    r_min, r_max = rows.min(), rows.max()
    c_min, c_max = cols.min(), cols.max()

    theta = np.radians(params['angle'])
    cos_t, sin_t = np.cos(theta), np.sin(theta)

    # ★ 调换：rows(纵向) → X 快轴（三角波）电压
    if r_min == r_max:
        vx0_all = np.full(len(rows), (params['x_min'] + params['x_max']) / 2.0)
    else:
        vx0_all = params['x_min'] + (rows.astype(float) - r_min) / float(r_max - r_min) * (params['x_max'] - params['x_min'])

    # ★ 调换：cols(横向) → Y 慢轴（三角波）电压
    if c_min == c_max:
        vy0_all = np.full(len(cols), (params['y_min'] + params['y_max']) / 2.0)
    else:
        vy0_all = params['y_min'] + (cols.astype(float) - c_min) / float(c_max - c_min) * (params['y_max'] - params['y_min'])

    cx = (params['x_min'] + params['x_max']) / 2.0
    cy = (params['y_min'] + params['y_max']) / 2.0

    dx = vx0_all - cx
    dy = vy0_all - cy
    vx_all = cx + dx * cos_t - dy * sin_t
    vy_all = cy + dx * sin_t + dy * cos_t

    x_out_list = []
    y_out_list = []

    # ★ 调换：外部循环为 cols（Y慢轴横向）逐列推进，内部按 rows（X快轴纵向）来回扫描
    unique_cols = np.unique(cols)
    # ★ Y轴改为往返（三角波）：升序扫一遍 + 降序再扫一遍，避免循环播放时电压瞬间跳变
    if len(unique_cols) > 1:
        col_order_full = np.concatenate([unique_cols, unique_cols[-2::-1]])
    else:
        col_order_full = unique_cols

    for line_idx, c in enumerate(col_order_full):
        mask = cols == c
        cur_rows = rows[mask]
        cur_vx = vx_all[mask]
        cur_vy = vy_all[mask]
        cur_dwells = grid_data[cur_rows, c]

        if line_idx % 2 == 0:
            order = np.argsort(cur_rows)
        else:
            order = np.argsort(cur_rows)[::-1]

        x_out_list.append(np.repeat(cur_vx[order], cur_dwells[order]))
        y_out_list.append(np.repeat(cur_vy[order], cur_dwells[order]))
        
    return np.concatenate(x_out_list), np.concatenate(y_out_list)


# --- 后台预览计算线程 ---
class PreviewThread(QThread):
    finished = pyqtSignal(object, object)

    def __init__(self, grid_data, params):
        super().__init__()
        self.grid_data = grid_data
        self.params = params

    def run(self):
        try:
            x_out, y_out = compute_trajectory(self.grid_data, self.params)
            self.finished.emit(x_out, y_out)
        except Exception:
            self.finished.emit(np.array([]), np.array([]))


# --- 后台导出线程 ---
class ExportThread(QThread):
    finished = pyqtSignal(str)
    progress = pyqtSignal(int)

    def __init__(self, grid_data, params):
        super().__init__()
        self.grid_data = grid_data
        self.params = params

    def run(self):
        try:
            x_out, y_out = compute_trajectory(self.grid_data, self.params)

            if len(x_out) == 0:
                self.finished.emit("错误：点阵中没有设置任何停留周期！")
                return

            fixed_vpp = 12.0
            sample_rate = int(self.params['computed_freq'])

            def write_rigol_csv(path, data_array, amp_vpp, data_number):
                with open(path, 'w', newline='') as f:
                    f.write("RIGOL:CSV DATA FILE\n")
                    f.write("TYPE:Arb\n")
                    f.write(f"AMP:{amp_vpp:.1f}Vpp\n")
                    f.write(f"DATA Number:{data_number}\n")
                    f.write("MODE:Insert\n")
                    f.write(f"Sample Rate:{sample_rate}\n")
                    f.write("FileHead Length:15\n")
                    for _ in range(8):
                        f.write("\n")
                    f.write('\n'.join(f"{val:.6f}" for val in data_array))
                    f.write('\n')

            base_path = self.params['path']
            if base_path.lower().endswith('.csv'):
                base_path = base_path[:-4]
            x_path = base_path + "_Y.csv"
            y_path = base_path + "_X.csv"

            write_rigol_csv(x_path, x_out, fixed_vpp, len(x_out))
            write_rigol_csv(y_path, y_out, fixed_vpp, len(y_out))

            self.finished.emit(
                f"成功导出 {len(x_out)} 个点！\n"
                f"头文件幅值固定：{fixed_vpp}Vpp\n"
                f"采样率：{sample_rate} Hz\n"
                f"X轴数据(文件名_Y)：{x_path}\n"
                f"Y轴数据(文件名_X)：{y_path}"
            )

        except Exception:
            import traceback
            self.finished.emit(f"导出失败，错误信息：\n{traceback.format_exc()}")


# --- 主界面 ---
class ScannerApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("面扫描波形生成器")
        self.resize(1100, 850)
        self.setMinimumSize(1100, 850)

        self.init_ui()
        self.load_cache()
        self.update_statistics()

    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QHBoxLayout(central_widget)

        left_panel = QVBoxLayout()

        zoom_bar = QHBoxLayout()
        lbl_zoom = QLabel("单元格大小:")
        btn_zoom_out = QPushButton("－")
        btn_zoom_out.setFixedWidth(32)
        btn_zoom_in = QPushButton("＋")
        btn_zoom_in.setFixedWidth(32)
        btn_zoom_reset = QPushButton("重置")
        btn_zoom_reset.setFixedWidth(48)
        self.lbl_zoom_val = QLabel("40×25")

        btn_heatmap = QPushButton("🌡️ 热力图")
        btn_heatmap.setFixedWidth(75)
        btn_heatmap.setCheckable(True)
        btn_heatmap.setStyleSheet("""
            QPushButton { background-color: #424242; color: white; border-radius: 3px; }
            QPushButton:checked { background-color: #E65100; color: white; font-weight: bold; }
        """)
        btn_heatmap.clicked.connect(self.toggle_heatmap)
        self.btn_heatmap = btn_heatmap

        zoom_bar.addWidget(lbl_zoom)
        zoom_bar.addWidget(btn_zoom_out)
        zoom_bar.addWidget(self.lbl_zoom_val)
        zoom_bar.addWidget(btn_zoom_in)
        zoom_bar.addWidget(btn_zoom_reset)
        zoom_bar.addWidget(btn_heatmap)
        zoom_bar.addStretch()

        self.view = QTableView()
        self.model = GridModel()
        self.view.setModel(self.model)
        self.view.setShowGrid(False)
        self.view.setGridStyle(Qt.NoPen)
        self.view.setAlternatingRowColors(False)
        self._cell_w = 40
        self._cell_h = 25
        self.view.horizontalHeader().setDefaultSectionSize(self._cell_w)
        self.view.verticalHeader().setDefaultSectionSize(self._cell_h)
        self.view.setContextMenuPolicy(Qt.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self.show_context_menu)

        self.heatmap_widget = HeatmapWidget()

        self.stack = QStackedWidget()
        self.stack.addWidget(self.view)
        self.stack.addWidget(self.heatmap_widget)

        btn_zoom_in.clicked.connect(self.zoom_in)
        btn_zoom_out.clicked.connect(self.zoom_out)
        btn_zoom_reset.clicked.connect(self.zoom_reset)

        left_panel.addLayout(zoom_bar)
        left_panel.addWidget(self.stack)
        main_layout.addLayout(left_panel, 7)

        control_panel = QVBoxLayout()
        self.params_widgets = {}

        param_group = QGroupBox("参数设置")
        param_group.setStyleSheet("QGroupBox { font-weight: bold; }")
        param_layout = QVBoxLayout()
        param_layout.setSpacing(4)

        for axis in ['X', 'Y']:
            # ★ 调换：标注清楚 X 对应纵向，Y 对应横向
            if axis == 'X':
                axis_hint = "（纵向 / 快轴 / 三角波）"
            else:
                axis_hint = "（横向 / 慢轴 / 三角波）"
            grp = QGroupBox(f"{axis} 轴边界映射电压范围 {axis_hint} (V)")
            g_layout = QHBoxLayout()

            spn_min = QDoubleSpinBox()
            spn_min.setRange(-15.0, 15.0)
            spn_min.setValue(-10.0)
            spn_min.setDecimals(3)
            spn_min.valueChanged.connect(self.auto_save)

            lbl_to = QLabel("映射到")
            lbl_to.setAlignment(Qt.AlignCenter)

            spn_max = QDoubleSpinBox()
            spn_max.setRange(-15.0, 15.0)
            spn_max.setValue(10.0)
            spn_max.setDecimals(3)
            spn_max.valueChanged.connect(self.auto_save)

            g_layout.addWidget(spn_min)
            g_layout.addWidget(lbl_to)
            g_layout.addWidget(spn_max)
            grp.setLayout(g_layout)
            param_layout.addWidget(grp)

            self.params_widgets[f'{axis.lower()}_min'] = spn_min
            self.params_widgets[f'{axis.lower()}_max'] = spn_max

        lbl_frame_rate = QLabel("面扫频率 (Hz):")
        self.spn_frame_rate = QDoubleSpinBox()
        self.spn_frame_rate.setRange(0.001, 100000.0)
        self.spn_frame_rate.setValue(1.0)
        self.spn_frame_rate.setDecimals(3)
        self.spn_frame_rate.setSingleStep(0.1)
        self.spn_frame_rate.setStyleSheet(
            "background-color: #fff9c4; color: #F57F17; font-weight: bold;")
        self.spn_frame_rate.valueChanged.connect(self.auto_save)
        param_layout.addWidget(lbl_frame_rate)
        param_layout.addWidget(self.spn_frame_rate)

        lbl_angle = QLabel("旋转角度 (°):")
        spn_angle = QDoubleSpinBox()
        spn_angle.setRange(-360.0, 360.0)
        spn_angle.setValue(0.0)
        spn_angle.setDecimals(3)
        spn_angle.setSingleStep(0.1)
        spn_angle.valueChanged.connect(self.auto_save)
        param_layout.addWidget(lbl_angle)
        param_layout.addWidget(spn_angle)
        self.params_widgets['angle'] = spn_angle

        param_group.setLayout(param_layout)
        control_panel.addWidget(param_group)

        preset_group = QGroupBox("预置停留周期")
        preset_group.setStyleSheet("QGroupBox { font-weight: bold; margin-top: 6px; }")
        preset_layout = QVBoxLayout()
        preset_layout.setSpacing(4)
        self.preset_spinboxes = []
        preset_colors = [
            ("#EF9A9A", "#B71C1C"),
            ("#A5D6A7", "#1B5E20"),
            ("#90CAF9", "#0D47A1"),
        ]
        preset_defaults = [40, 26, 13]
        preset_names = ["增加", "一般", "减少"]
        for i in range(3):
            row = QHBoxLayout()
            lbl = QLabel(preset_names[i])
            bg, fg = preset_colors[i]
            lbl.setStyleSheet(
                f"background-color:{bg}; color:{fg}; font-weight:bold;"
                f"padding:2px 8px; border-radius:3px; min-width:36px;"
            )
            lbl.setAlignment(Qt.AlignCenter)
            spn = QSpinBox()
            spn.setRange(0, 200)
            spn.setValue(preset_defaults[i])
            spn.setStyleSheet(f"background-color:{bg}; color:{fg}; font-weight:bold;")
            spn.valueChanged.connect(self._on_preset_changed)
            row.addWidget(lbl)
            row.addWidget(spn)
            preset_layout.addLayout(row)
            self.preset_spinboxes.append(spn)
        preset_group.setLayout(preset_layout)
        control_panel.addWidget(preset_group)

        stat_group = QGroupBox("数据统计（点击刷新后更新）")
        stat_group.setStyleSheet("QGroupBox { font-weight: bold; margin-top: 6px; }")
        stat_layout = QVBoxLayout()
        stat_layout.setSpacing(2)

        def make_stat_row(label_text, color):
            lbl = QLabel(label_text)
            txt = QLineEdit()
            txt.setReadOnly(True)
            txt.setStyleSheet(
                f"background-color: #f0f0f0; color: {color}; font-weight: bold;")
            stat_layout.addWidget(lbl)
            stat_layout.addWidget(txt)
            return txt

        self.txt_total    = make_stat_row("全部点数:",            "#d32f2f")
        self.txt_freq     = make_stat_row("采样率 (Hz):",         "#1976D2")
        # ★ 调换标注：X轴=纵向快轴，Y轴=横向慢轴
        self.txt_x_points = make_stat_row("X轴点数（纵向）:",     "#E65100")
        self.txt_y_points = make_stat_row("Y轴点数（横向）:",     "#E65100")
        self.txt_x_freq   = make_stat_row("X轴频率（快轴/三角波）(Hz):", "#388E3C")
        self.txt_y_freq   = make_stat_row("Y轴频率（慢轴/三角波）(Hz):", "#388E3C")

        stat_group.setLayout(stat_layout)
        control_panel.addWidget(stat_group)

        osc_group = QGroupBox("轨迹波形预览")
        osc_group.setStyleSheet("QGroupBox { font-weight: bold; margin-top: 6px; }")
        osc_layout = QVBoxLayout()
        osc_layout.setSpacing(4)

        self.osc_x = OscilloscopeWidget("X轴 (纵向/快轴/三角波)")
        self.osc_y = OscilloscopeWidget("Y轴 (横向/慢轴/三角波)")

        btn_preview = QPushButton("🔄 刷新统计 & 波形预览")
        btn_preview.clicked.connect(self.update_preview)

        osc_layout.addWidget(self.osc_x)
        osc_layout.addWidget(self.osc_y)
        osc_layout.addWidget(btn_preview)
        osc_group.setLayout(osc_layout)
        control_panel.addWidget(osc_group)

        btn_import = QPushButton("导入 Excel/CSV 点阵")
        btn_import.clicked.connect(self.import_data)

        btn_export = QPushButton("生成并导出轨迹 (CSV)")
        btn_export.setStyleSheet(
            "background-color: #2E7D32; color: white; font-weight: bold;"
            "height: 40px; margin-top: 10px;")
        btn_export.clicked.connect(self.start_export)

        self.pbar = QProgressBar()
        self.pbar.hide()

        control_panel.addStretch()
        control_panel.addWidget(btn_import)
        control_panel.addWidget(btn_export)
        control_panel.addWidget(self.pbar)

        control_container = QWidget()
        control_container.setLayout(control_panel)

        scroll = QScrollArea()
        scroll.setWidget(control_container)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setMinimumWidth(280)
        scroll.setMaximumWidth(380)

        main_layout.addWidget(scroll, 3)

        self.model.dataChanged.connect(self.auto_save)
        self.model.layoutChanged.connect(self.auto_save)

    def toggle_heatmap(self, checked):
        if checked:
            self.heatmap_widget.set_data(self.model._data)
            self.stack.setCurrentIndex(1)
            self.lbl_zoom_val.setText("热力图")
        else:
            self.stack.setCurrentIndex(0)
            self.lbl_zoom_val.setText(f"{self._cell_w}×{self._cell_h}")

    def _apply_zoom(self):
        if self.stack.currentIndex() == 1:
            self.btn_heatmap.setChecked(False)
            self.stack.setCurrentIndex(0)

        self.view.horizontalHeader().setDefaultSectionSize(self._cell_w)
        self.view.verticalHeader().setDefaultSectionSize(self._cell_h)
        self.lbl_zoom_val.setText(f"{self._cell_w}×{self._cell_h}")

        hide = self._cell_w <= 8 or self._cell_h <= 8
        self.model.hide_text = hide

        if hide:
            self.view.horizontalHeader().hide()
            self.view.verticalHeader().hide()
            self.view.setShowGrid(False)
            self.view.setStyleSheet("""
                QTableView {
                    border: none;
                    background: #141414;
                    gridline-color: transparent;
                    selection-background-color: transparent;
                }
                QTableView::item {
                    border: none;
                    padding: 0px;
                    margin: 0px;
                }
            """)
        else:
            self.view.horizontalHeader().show()
            self.view.verticalHeader().show()
            self.view.setShowGrid(True)
            self.view.setStyleSheet("")

        self.model.layoutChanged.emit()

    def zoom_in(self):
        self._cell_w = min(self._cell_w + 8, 120)
        self._cell_h = min(self._cell_h + 5, 80)
        self._apply_zoom()

    def zoom_out(self):
        self._cell_w = max(self._cell_w - 4, 8)
        self._cell_h = max(self._cell_h - 2, 8)
        self._apply_zoom()

    def zoom_reset(self):
        self._cell_w, self._cell_h = 40, 25
        self._apply_zoom()

    def _get_actual_total_and_steps(self):
        """计算包含Y轴往返逻辑后的实际总点数和有效扫描列数"""
        rows, cols = np.where(self.model._data > 0)
        if len(cols) == 0:
            return 0, 0
            
        unique_cols = np.unique(cols)
        if len(unique_cols) > 1:
            # Y轴往返：升序扫一遍 + 降序扫一遍（剔除最后一个防止重复）
            col_order_full = np.concatenate([unique_cols, unique_cols[-2::-1]])
        else:
            col_order_full = unique_cols
            
        # 真实总点数：按实际遍历的列序列，累积对应的停留周期
        total_points = sum(int(np.sum(self.model._data[:, c])) for c in col_order_full)
        return total_points, len(col_order_full)
    
    def update_statistics(self):
        total, y_steps = self._get_actual_total_and_steps()
        self.txt_total.setText(f"{total:,}")
        frame_rate = self.spn_frame_rate.value()
        
        if total > 0:
            computed_freq = total * frame_rate
            self.txt_freq.setText(f"{computed_freq:,.1f}")
            rows, cols = np.where(self.model._data > 0)

            # ★ 调换：纵向rows=X轴，横向cols=Y轴
            x_lines = len(np.unique(rows))   # X轴（纵向）占用的行数
            y_lines = len(np.unique(cols))   # Y轴（横向）占用的独立列数

            self.txt_x_points.setText(f"{x_lines:,}")
            self.txt_y_points.setText(f"{y_lines:,}")

            # X快轴每帧扫描次数 = 实际往返走过的总列数
            self.txt_x_freq.setText(f"{frame_rate * y_steps:.3f}")

            # Y慢轴每帧推进一次
            self.txt_y_freq.setText(f"{frame_rate:.3f}")
        else:
            self.txt_freq.setText("0.0")
            self.txt_x_points.setText("0")
            self.txt_y_points.setText("0")
            self.txt_x_freq.setText("0.000")
            self.txt_y_freq.setText("0.000")

    def _build_params(self):
        params = {k: v.value() for k, v in self.params_widgets.items()}
        # 使用真实的往返点数计算，替代原来的 total = int(np.sum(self.model._data))
        total, _ = self._get_actual_total_and_steps()
        
        frame_rate = self.spn_frame_rate.value()
        params['frame_rate'] = frame_rate
        params['computed_freq'] = total * frame_rate
        return params

    def update_preview(self):
        self.update_statistics()
        params = self._build_params()
        self.preview_thread = PreviewThread(self.model._data.copy(), params)
        self.preview_thread.finished.connect(self.on_preview_finished)
        self.preview_thread.start()

    def on_preview_finished(self, x_data, y_data):
        if len(x_data) > 0:
            self.osc_x.set_waveform(x_data)
            self.osc_y.set_waveform(y_data)
        else:
            self.osc_x.set_waveform(np.array([]))
            self.osc_y.set_waveform(np.array([]))

    def _on_preset_changed(self):
        for i, spn in enumerate(self.preset_spinboxes):
            PRESETS[i]["value"] = spn.value()
        self.model.layoutChanged.emit()
        if self.stack.currentIndex() == 1:
            self.heatmap_widget.set_data(self.model._data)

    def show_context_menu(self, pos):
        menu = QMenu()
        preset_actions = []
        for p in PRESETS:
            action = menu.addAction(f"填充「{p['name']}」= {p['value']}")
            preset_actions.append((action, p["value"]))
        menu.addSeparator()
        fill_action = menu.addAction("自定义填充...")
        clear_action = menu.addAction("清空选中区域（置0）")

        action = menu.exec_(self.view.viewport().mapToGlobal(pos))
        indices = self.view.selectedIndexes()
        if not indices:
            return
        rows = [idx.row() for idx in indices]
        cols = [idx.column() for idx in indices]

        for preset_action, preset_val in preset_actions:
            if action == preset_action:
                self.model._data[np.ix_(rows, cols)] = preset_val
                self.model.layoutChanged.emit()
                self.auto_save()
                return

        if action == fill_action:
            from PyQt5.QtWidgets import QInputDialog
            val, ok = QInputDialog.getInt(self, "自定义填充", "输入停留周期 (0-200):", 0, 0, 200)
            if ok:
                self.model._data[np.ix_(rows, cols)] = val
                self.model.layoutChanged.emit()
                self.auto_save()
        elif action == clear_action:
            self.model._data[np.ix_(rows, cols)] = 0
            self.model.layoutChanged.emit()
            self.auto_save()

    def auto_save(self):
        cache_data = {
            'grid': self.model._data.tolist(),
            'params': {k: v.value() for k, v in self.params_widgets.items()},
            'presets': [spn.value() for spn in self.preset_spinboxes],
            'frame_rate': self.spn_frame_rate.value(),
        }
        with open(CACHE_FILE, 'w') as f:
            json.dump(cache_data, f)
        if self.stack.currentIndex() == 1:
            self.heatmap_widget.set_data(self.model._data)

    def load_cache(self):
        if os.path.exists(CACHE_FILE):
            try:
                with open(CACHE_FILE, 'r') as f:
                    cache_data = json.load(f)
                    self.model._data = np.array(cache_data['grid'], dtype=int)
                    p_vals = cache_data.get('params', {})
                    for k, v in p_vals.items():
                        if k in self.params_widgets:
                            self.params_widgets[k].setValue(v)
                    preset_vals = cache_data.get('presets', [])
                    for i, v in enumerate(preset_vals):
                        if i < len(self.preset_spinboxes):
                            self.preset_spinboxes[i].setValue(v)
                    if 'frame_rate' in cache_data:
                        self.spn_frame_rate.setValue(cache_data['frame_rate'])
                    self.model.layoutChanged.emit()
            except Exception as e:
                print(f"加载缓存失败: {e}")

    def import_data(self):
        path, _ = QFileDialog.getOpenFileName(self, "导入点阵", "", "Excel/CSV Files (*.xlsx *.csv)")
        if path:
            try:
                df = pd.read_excel(path) if path.endswith('.xlsx') else pd.read_csv(path)
                data_np = df.to_numpy()
                target = np.zeros((GRID_SIZE, GRID_SIZE), dtype=int)
                r, c = min(data_np.shape[0], GRID_SIZE), min(data_np.shape[1], GRID_SIZE)
                target[:r, :c] = data_np[:r, :c]
                self.model._data = target
                self.model.layoutChanged.emit()
                self.auto_save()
                QMessageBox.information(self, "完成", "数据导入成功！")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"导入失败: {str(e)}")

    def start_export(self):
        path, _ = QFileDialog.getSaveFileName(self, "导出CSV轨迹", "trajectory.csv", "CSV Files (*.csv)")
        if not path:
            return
        calc_params = self._build_params()
        calc_params['path'] = path
        self.pbar.show()
        self.pbar.setRange(0, 0)
        self.thread = ExportThread(self.model._data.copy(), calc_params)
        self.thread.finished.connect(self.on_export_finished)
        self.thread.start()

    def on_export_finished(self, msg):
        self.pbar.hide()
        QMessageBox.information(self, "导出状态", msg)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = ScannerApp()
    window.show()
    sys.exit(app.exec_())