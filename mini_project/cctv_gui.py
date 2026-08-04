import sys
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton,
    QHBoxLayout, QVBoxLayout, QFrame, QTableWidget, QTableWidgetItem,
    QHeaderView
)
from PySide6.QtCore import Slot, Qt, QTimer, QDateTime
from PySide6.QtGui import QImage, QPixmap, QKeyEvent, QFont

from tracking import Tracking  # tracking.py 모듈에서 Tracking 스레드 로드


class CCTVApp(QMainWindow):
    # 상태별 스타일 (정상/위험) - initUI, update_status 양쪽에서 재사용
    STYLE_NORMAL = {
        "badge_text": "SYSTEM NORMAL",
        "badge_style": """
            background-color: #1A382B; color: #00FF66;
            border: 1px solid #00FF66; border-radius: 4px; padding: 4px 10px;
        """,
        "video_border": "border: 2px solid #00FF66; background-color: #000000;",
    }
    STYLE_CAUTION = {
        "badge_text": " CAUTION: KNIFE DETECTED (NO PERSON)",
        "badge_style": """
            background-color: #4A3B00; color: #FFD633;
            border: 1px solid #FFD633; border-radius: 4px; padding: 4px 10px;
        """,
        "video_border": "border: 2px solid #FFD633; background-color: #000000;",
    }
    STYLE_DANGER = {
        "badge_text": " WARNING: KNIFE DETECTED",
        "badge_style": """
            background-color: #4A0000; color: #FF3333;
            border: 1px solid #FF3333; border-radius: 4px; padding: 4px 10px;
        """,
        "video_border": "border: 2px solid #FF3333; background-color: #000000;",
    }

    # 위험 레벨 (tracking.py의 LEVEL_* 과 동일하게 매핑)
    LEVEL_NORMAL = 0
    LEVEL_CAUTION = 1
    LEVEL_DANGER = 2

    # 확대 모드 정의 (버튼/키 -> tracking.zoom_mode 값)
    ZOOM_PERSON = 1
    ZOOM_KNIFE = 2

    def __init__(self):
        super().__init__()
        # 5초마다 로그에 기록할 최근 상태 저장용 변수
        self.last_fps = 0.0
        self.last_pan = 90.0
        self.last_tilt = 90.0
        self.last_danger_level = self.LEVEL_NORMAL

        self.initUI()

        # Tracking 스레드 객체 생성 및 시그널 연결
        self.tracking = Tracking()
        self.tracking.frame_signal.connect(self.update_frame)
        self.tracking.status_signal.connect(self.update_status)
        self.tracking.start()

        # 5초 간격 탐지 로그 타이머 설정
        self.log_timer = QTimer(self)
        self.log_timer.setInterval(5000)  # 5,000ms = 5초
        self.log_timer.timeout.connect(self.record_detection_log)
        self.log_timer.start()

    def initUI(self):
        self.setWindowTitle("CCTV SECURITY CONTROL SYSTEM - DEFENSE MODE")
        self.setFixedSize(1200, 820)  # 로그 창 확보를 위해 가로 너비 확장 (840 -> 1200)
        self.setStyleSheet("background-color: #0A0A0C; color: #E0E0E0;")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(15, 15, 15, 15)

        # 1. Title Bar
        top_bar = QHBoxLayout()
        title_label = QLabel(" SMART SECURITY CCTV CONTROLLER")
        title_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        title_label.setStyleSheet("color: #00FF66;")

        self.status_badge = QLabel(self.STYLE_NORMAL["badge_text"])
        self.status_badge.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        self.status_badge.setStyleSheet(self.STYLE_NORMAL["badge_style"])

        top_bar.addWidget(title_label)
        top_bar.addStretch()
        top_bar.addWidget(self.status_badge)
        main_layout.addLayout(top_bar)

        # 2. Main Body (Camera View + Detection Log Table)
        body_layout = QHBoxLayout()

        # 2-1. Left Side: Video & Telemetry Area
        left_layout = QVBoxLayout()

        self.video_label = QLabel(self)
        self.video_label.setFixedSize(640, 480)
        self.video_label.setStyleSheet(self.STYLE_NORMAL["video_border"])
        self.video_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        video_container = QHBoxLayout()
        video_container.addStretch()
        video_container.addWidget(self.video_label)
        video_container.addStretch()
        left_layout.addLayout(video_container)

        # Telemetry
        info_box = QHBoxLayout()
        info_box.setContentsMargins(20, 10, 20, 5)

        self.lbl_fps = QLabel("FPS: 0.0")
        self.lbl_pan = QLabel("PAN: 90.0°")
        self.lbl_tilt = QLabel("TILT: 90.0°")

        info_style = "color: #888888; font-size: 13px; font-weight: bold;"
        for lbl in (self.lbl_fps, self.lbl_pan, self.lbl_tilt):
            lbl.setStyleSheet(info_style)

        info_box.addWidget(self.lbl_fps)
        info_box.addStretch()
        info_box.addWidget(self.lbl_pan)
        info_box.addStretch()
        info_box.addWidget(self.lbl_tilt)
        left_layout.addLayout(info_box)

        body_layout.addLayout(left_layout, stretch=2)

        # 2-2. Right Side: Detection Logs Section
        right_layout = QVBoxLayout()

        log_title = QLabel("DETECTION EVENT LOGS (5s Interval)")
        log_title.setFont(QFont("Arial", 11, QFont.Weight.Bold))
        log_title.setStyleSheet("color: #00FF66; margin-bottom: 4px;")
        right_layout.addWidget(log_title)

        # Log Table Widget
        self.log_table = QTableWidget(0, 3)
        self.log_table.setHorizontalHeaderLabels(["TIME", "STATUS", "ZOOM MODE"])
        self.log_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.log_table.verticalHeader().setVisible(False)
        self.log_table.setStyleSheet("""
            QTableWidget {
                background-color: #121216;
                gridline-color: #222222;
                border: 1px solid #00FF66;
                color: #E0E0E0;
                font-size: 12px;
            }
            QHeaderView::section {
                background-color: #1A1A22;
                color: #00FF66;
                padding: 6px;
                font-weight: bold;
                border: 1px solid #222222;
            }
        """)
        right_layout.addWidget(self.log_table)

        body_layout.addLayout(right_layout, stretch=1)
        main_layout.addLayout(body_layout)

        # Line Separator
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("color: #222222;")
        main_layout.addWidget(line)

        # 3. Control Buttons
        button_layout = QHBoxLayout()
        button_layout.setSpacing(15)

        btn_style = """
            QPushButton {
                background-color: #16161A; color: #00FF66;
                border: 1px solid #00FF66; border-radius: 6px;
                font-size: 13px; font-weight: bold; padding: 14px;
            }
            QPushButton:hover { background-color: #00FF66; color: #000000; }
            QPushButton:pressed { background-color: #009933; }
        """

        self.btn1 = QPushButton("[1] 사람 확대 (PERSON)", self)
        self.btn2 = QPushButton("[2] 칼 확대 (KNIFE)", self)
        self.btn3 = QPushButton("[SPACE] 일시정지 / 재생", self)

        for btn in (self.btn1, self.btn2, self.btn3):
            btn.setStyleSheet(btn_style)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.btn1.clicked.connect(lambda: self.toggle_zoom_mode(self.ZOOM_PERSON))
        self.btn2.clicked.connect(lambda: self.toggle_zoom_mode(self.ZOOM_KNIFE))
        self.btn3.clicked.connect(self.toggle_pause)

        button_layout.addWidget(self.btn1)
        button_layout.addWidget(self.btn2)
        button_layout.addWidget(self.btn3)
        main_layout.addLayout(button_layout)

        container = QWidget()
        container.setLayout(main_layout)
        self.setCentralWidget(container)

    @Slot(QImage)
    def update_frame(self, q_img):
        self.video_label.setPixmap(QPixmap.fromImage(q_img))

    @Slot(float, float, float, int)
    def update_status(self, fps, pan, tilt, danger_level):
        self.last_fps = fps
        self.last_pan = pan
        self.last_tilt = tilt
        self.last_danger_level = danger_level

        self.lbl_fps.setText(f"FPS: {fps:.1f}")
        self.lbl_pan.setText(f"PAN: {pan:.1f}°")
        self.lbl_tilt.setText(f"TILT: {tilt:.1f}°")

        # 위험 레벨(NORMAL/CAUTION/DANGER)에 따라 뱃지/테두리 스타일 갱신
        self._apply_status_style(danger_level)

    def _apply_status_style(self, danger_level: int):
        """레벨에 맞는 뱃지 텍스트, 색상, 비디오 테두리를 한 번에 적용"""
        if danger_level == self.LEVEL_DANGER:
            style = self.STYLE_DANGER
        elif danger_level == self.LEVEL_CAUTION:
            style = self.STYLE_CAUTION
        else:
            style = self.STYLE_NORMAL
        self.status_badge.setText(style["badge_text"])
        self.status_badge.setStyleSheet(style["badge_style"])
        self.video_label.setStyleSheet(style["video_border"])

    def record_detection_log(self):
        """5초마다 실행되어 현재 상태를 우측 로그 테이블에 추가합니다."""
        time_str = QDateTime.currentDateTime().toString("hh:mm:ss")
        if self.last_danger_level == self.LEVEL_DANGER:
            status_text = "DANGER"
        elif self.last_danger_level == self.LEVEL_CAUTION:
            status_text = "CAUTION"
        else:
            status_text = "NORMAL"

        zoom_text = "DEFAULT"
        if hasattr(self, 'tracking'):
            if self.tracking.zoom_mode == self.ZOOM_PERSON:
                zoom_text = "PERSON"
            elif self.tracking.zoom_mode == self.ZOOM_KNIFE:
                zoom_text = "KNIFE"

        row_position = self.log_table.rowCount()
        self.log_table.insertRow(row_position)

        item_time = QTableWidgetItem(time_str)
        item_status = QTableWidgetItem(status_text)
        item_zoom = QTableWidgetItem(zoom_text)

        item_time.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item_status.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        item_zoom.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

        if self.last_danger_level == self.LEVEL_DANGER:
            item_status.setForeground(Qt.GlobalColor.red)
        elif self.last_danger_level == self.LEVEL_CAUTION:
            item_status.setForeground(Qt.GlobalColor.yellow)
        else:
            item_status.setForeground(Qt.GlobalColor.green)

        self.log_table.setItem(row_position, 0, item_time)
        self.log_table.setItem(row_position, 1, item_status)
        self.log_table.setItem(row_position, 2, item_zoom)

        # 최하단으로 스크롤 자동 이동
        self.log_table.scrollToBottom()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_1:
            self.btn1.animateClick()
        elif event.key() == Qt.Key.Key_2:
            self.btn2.animateClick()
        elif event.key() == Qt.Key.Key_Space:
            self.btn3.animateClick()
            event.accept()
        elif event.key() == Qt.Key.Key_Q:
            self.close()
        else:
            super().keyPressEvent(event)

    def toggle_zoom_mode(self, mode: int):
        """PERSON/KNIFE 확대 버튼 공통 처리 (기존 set_zoom_person/set_zoom_knife 통합)"""
        if self.tracking.zoom_mode != mode:
            self.tracking.zoom_mode = mode
            self.tracking.no_detect_counter = 45
        else:
            self.tracking.zoom_mode = 0

    def toggle_pause(self):
        self.tracking.is_paused = not self.tracking.is_paused

    def closeEvent(self, event):
        self.log_timer.stop()
        self.tracking.stop()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CCTVApp()
    window.show()
    sys.exit(app.exec())
