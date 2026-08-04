import os
import cv2
import time
import math
from datetime import datetime
from ultralytics import YOLO
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from pid import PID  # 분리한 PID 클래스 불러오기

# Hardware import 예외 처리
try:
    import board
    import busio
    from adafruit_servokit import ServoKit
    from picamera2 import Picamera2
    HW_AVAILABLE = True
except ImportError:
    HW_AVAILABLE = False


class Tracking(QThread):
    frame_signal = Signal(QImage)
    status_signal = Signal(float, float, float, int)  # fps, pan, tilt, danger_level

    PERSON_CLASS_ID = 0
    KNIFE_CLASS_ID = 1
    PROXIMITY_THRESHOLD = 300  # 사람과 칼 사이의 위험 임계 거리(픽셀 단위)
    HOLD_FRAMES = 5

    # 위험 레벨 정의
    LEVEL_NORMAL = 0
    LEVEL_CAUTION = 1   # 칼만 감지되고 사람이 화면에 안 보임
    LEVEL_DANGER = 2    # 사람+칼 모두 감지되고 거리가 가까움

    COLOR_YELLOW = (0, 255, 255)  # BGR: 주의 표시용

    # BGR 색상 정의 (OpenCV 기준)
    COLOR_BLUE = (255, 0, 0)   # 사람: 파란색
    COLOR_RED = (0, 0, 255)    # 칼: 빨간색
    COLOR_WHITE = (255, 255, 255)

    def __init__(self):
        super().__init__()
        self.running = True
        self.is_paused = False
        self.zoom_mode = 0  # 0: Normal, 1: Person, 2: Knife
        self.no_detect_counter = 0

        # 하드웨어 및 각도 초기화
        self.HOME_PAN = 90.0
        self.HOME_TILT = 90.0
        self.pan_angle = self.HOME_PAN
        self.tilt_angle = self.HOME_TILT
        self.PAN_MIN, self.PAN_MAX = 0, 180
        self.TILT_MIN, self.TILT_MAX = 30, 130

        # 미감지 타임아웃 관련
        self.last_detection_time = time.time()
        self.RESET_TIMEOUT = 5.0

        if HW_AVAILABLE:
            try:
                i2c_bus = busio.I2C(board.SCL, board.SDA)
                self.kit = ServoKit(channels=16, i2c=i2c_bus)
                self.kit.servo[0].set_pulse_width_range(500, 2500)
                self.kit.servo[1].set_pulse_width_range(500, 2500)
                self.kit.servo[0].angle = self.pan_angle
                self.kit.servo[1].angle = self.tilt_angle
            except Exception as e:
                print(f"[ERROR] ServoKit 초기화 실패: {e}")
                self.kit = None
        else:
            self.kit = None

        # PID 컨트롤러 초기화
        self.pan_pid = PID(kp=0.025, ki=0.0, kd=0.01)
        self.tilt_pid = PID(kp=0.025, ki=0.0, kd=0.01)

        self.TARGET_SMOOTH_ALPHA = 0.3
        self.smoothed_target_x = None
        self.smoothed_target_y = None
        self.DEAD_ZONE = 40
        self.PAN_INVERT = True
        self.TILT_INVERT = False

        # YOLO 로드 (중복돼 있던 model_path 재할당 제거)
        model_path = "mini_project_ncnn_model"
        self.model = YOLO(model_path)

    def _detect_danger(self, persons, knives):
        """위험 레벨 판단.
        - LEVEL_DANGER : 사람+칼이 모두 감지되고 PROXIMITY_THRESHOLD 이내로 가까움
        - LEVEL_CAUTION: 칼만 감지되고 사람이 화면에 안 보임 (사람이 근처에 있을 수 있으니 주의만)
        - LEVEL_NORMAL : 그 외
        반환: (level, close_pairs[(person_center, knife_center, dist), ...])
        """
        level = self.LEVEL_NORMAL
        close_pairs = []

        if len(knives) > 0:
            if len(persons) > 0:
                for px1, py1, px2, py2, pcx, pcy in persons:
                    for kx1, ky1, kx2, ky2, kcx, kcy in knives:
                        dist = math.hypot(pcx - kcx, pcy - kcy)
                        if dist <= self.PROXIMITY_THRESHOLD:
                            level = self.LEVEL_DANGER
                            close_pairs.append(((pcx, pcy), (kcx, kcy), dist))
            else:
                level = self.LEVEL_CAUTION

        return level, close_pairs

    def run(self):
        # 카메라 해상도 1280x720 (HD)
        FRAME_W, FRAME_H = 1280, 720
        CENTER_X, CENTER_Y = FRAME_W // 2, FRAME_H // 2

        if HW_AVAILABLE:
            picam2 = Picamera2()
            config = picam2.create_preview_configuration(main={"size": (FRAME_W, FRAME_H), "format": "RGB888"})
            picam2.configure(config)
            picam2.start()
            time.sleep(1)
        else:
            cap = cv2.VideoCapture(0)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_W)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_H)

        prev_time = time.time()
        danger_hold_counter = 0
        caution_hold_counter = 0

        while self.running:
            if self.is_paused:
                self.msleep(30)
                continue

            if HW_AVAILABLE:
                frame = picam2.capture_array()
            else:
                ret, frame = cap.read()
                if not ret:
                    continue

            curr_time = time.time()
            fps = 1 / (curr_time - prev_time) if (curr_time - prev_time) > 0 else 0
            prev_time = curr_time

            results = self.model(frame, conf=0.5, imgsz=320, verbose=False)

            persons = []
            knives = []
            detections_to_draw = []
            target_crop = None

            if results[0].boxes is not None:
                for box in results[0].boxes:
                    cls = int(box.cls[0])
                    conf = float(box.conf[0])
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2

                    if cls == self.PERSON_CLASS_ID:
                        persons.append((x1, y1, x2, y2, cx, cy))
                        detections_to_draw.append(("Person", conf, x1, y1, x2, y2, self.COLOR_BLUE))
                    elif cls == self.KNIFE_CLASS_ID:
                        knives.append((x1, y1, x2, y2, cx, cy))
                        detections_to_draw.append(("Knife", conf, x1, y1, x2, y2, self.COLOR_RED))

                    # Zoom Crop 처리
                    if self.zoom_mode == 1 and cls == self.PERSON_CLASS_ID and target_crop is None:
                        bw, bh = x2 - x1, y2 - y1
                        cx1, cy1 = max(0, x1 - int(bw * 0.2)), max(0, y1 - int(bh * 0.2))
                        cx2, cy2 = min(FRAME_W, x2 + int(bw * 0.2)), min(FRAME_H, y2 + int(bh * 0.3))
                        target_crop = frame[cy1:cy2, cx1:cx2]
                    elif self.zoom_mode == 2 and cls == self.KNIFE_CLASS_ID and target_crop is None:
                        bw, bh = x2 - x1, y2 - y1
                        cx1, cy1 = max(0, x1 - int(bw * 0.3)), max(0, y1 - int(bh * 0.3))
                        cx2, cy2 = min(FRAME_W, x2 + int(bw * 0.3)), min(FRAME_H, y2 + int(bh * 0.3))
                        target_crop = frame[cy1:cy2, cx1:cx2]

            # -------------------------------------------------------------
            # [사람-칼 근접 조건 판단 로직] -> _detect_danger()로 분리
            # -------------------------------------------------------------
            raw_level, close_pairs = self._detect_danger(persons, knives)

            # 각 레벨별로 HOLD_FRAMES만큼 유지해서 깜빡임(플리커) 방지
            if danger_hold_counter > 0:
                danger_hold_counter -= 1
            if caution_hold_counter > 0:
                caution_hold_counter -= 1

            if raw_level == self.LEVEL_DANGER:
                danger_hold_counter = self.HOLD_FRAMES
                caution_hold_counter = 0  # DANGER가 CAUTION보다 우선
            elif raw_level == self.LEVEL_CAUTION:
                caution_hold_counter = self.HOLD_FRAMES

            if danger_hold_counter > 0:
                danger_level = self.LEVEL_DANGER
            elif caution_hold_counter > 0:
                danger_level = self.LEVEL_CAUTION
            else:
                danger_level = self.LEVEL_NORMAL

            # 서보 제어 및 복귀 (칼 대상 추적)
            if knives:
                self.last_detection_time = curr_time
                kx1, ky1, kx2, ky2, kcx, kcy = knives[0]
                raw_target_x, raw_target_y = kcx, kcy

                if self.smoothed_target_x is None:
                    self.smoothed_target_x, self.smoothed_target_y = raw_target_x, raw_target_y
                else:
                    self.smoothed_target_x = (self.TARGET_SMOOTH_ALPHA * raw_target_x + (1 - self.TARGET_SMOOTH_ALPHA) * self.smoothed_target_x)
                    self.smoothed_target_y = (self.TARGET_SMOOTH_ALPHA * raw_target_y + (1 - self.TARGET_SMOOTH_ALPHA) * self.smoothed_target_y)

                err_x = self.smoothed_target_x - CENTER_X
                err_y = self.smoothed_target_y - CENTER_Y

                if abs(err_x) > self.DEAD_ZONE:
                    step = self.pan_pid.update(err_x, self.smoothed_target_x)
                    if self.PAN_INVERT: step = -step
                    new_pan = max(self.PAN_MIN, min(self.PAN_MAX, self.pan_angle + step))
                    if abs(new_pan - self.pan_angle) > 0.15:
                        self.pan_angle = new_pan
                        if self.kit: self.kit.servo[0].angle = self.pan_angle
                else:
                    self.pan_pid.reset()

                if abs(err_y) > self.DEAD_ZONE:
                    step = self.tilt_pid.update(err_y, self.smoothed_target_y)
                    if self.TILT_INVERT: step = -step
                    new_tilt = max(self.TILT_MIN, min(self.TILT_MAX, self.tilt_angle + step))
                    if abs(new_tilt - self.tilt_angle) > 0.15:
                        self.tilt_angle = new_tilt
                        if self.kit: self.kit.servo[1].angle = self.tilt_angle
                else:
                    self.tilt_pid.reset()

            else:
                self.pan_pid.reset()
                self.tilt_pid.reset()
                self.smoothed_target_x = None
                self.smoothed_target_y = None

                # 5초 초과 시 자동 복귀
                if curr_time - self.last_detection_time > self.RESET_TIMEOUT:
                    pan_err = self.HOME_PAN - self.pan_angle
                    tilt_err = self.HOME_TILT - self.tilt_angle

                    if abs(pan_err) > 0.5:
                        self.pan_angle += max(-1.0, min(1.0, pan_err * 0.1))
                        if self.kit: self.kit.servo[0].angle = self.pan_angle

                    if abs(tilt_err) > 0.5:
                        self.tilt_angle += max(-1.0, min(1.0, tilt_err * 0.1))
                        if self.kit: self.kit.servo[1].angle = self.tilt_angle

            annotated_frame = frame.copy()

            # -------------------------------------------------------------
            # [커스텀 Bounding Box 그리기: 사람은 파란박스, 칼은 빨간박스]
            # -------------------------------------------------------------
            for label, conf, x1, y1, x2, y2, color in detections_to_draw:
                cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)

                caption = f"{label} {int(conf * 100)}%"
                (text_w, text_h), baseline = cv2.getTextSize(caption, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)

                label_y1 = max(y1 - text_h - 6, 0)
                label_y2 = y1 if y1 - text_h - 6 >= 0 else text_h + 6

                cv2.rectangle(annotated_frame, (x1, label_y1), (x1 + text_w + 6, label_y2), color, -1)
                cv2.putText(annotated_frame, caption, (x1 + 3, label_y2 - 3),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, self.COLOR_WHITE, 1, cv2.LINE_AA)

            # 사람과 칼이 가까울 때 화면 오버레이 연출 (빨간 연결선 및 위험 라벨)
            for p_pt, k_pt, d_val in close_pairs:
                cv2.line(annotated_frame, p_pt, k_pt, (0, 0, 255), 3)
                mid_x = (p_pt[0] + k_pt[0]) // 2
                mid_y = (p_pt[1] + k_pt[1]) // 2
                cv2.putText(annotated_frame, f"DANGER CLOSE! ({int(d_val)}px)", (mid_x - 80, mid_y - 10),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2, cv2.LINE_AA)

            if self.zoom_mode != 0:
                if target_crop is not None and target_crop.size > 0:
                    annotated_frame = cv2.resize(target_crop, (FRAME_W, FRAME_H), interpolation=cv2.INTER_CUBIC)
                    mode_str = "PERSON ZOOM" if self.zoom_mode == 1 else "KNIFE ZOOM"
                    cv2.putText(annotated_frame, f"[{mode_str}]", (30, 60), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2)
                else:
                    if self.no_detect_counter > 0:
                        self.no_detect_counter -= 1
                        if (self.no_detect_counter // 8) % 2 == 1:
                            overlay = annotated_frame.copy()
                            target_str = "PERSON" if self.zoom_mode == 1 else "KNIFE"
                            cv2.rectangle(overlay, (340, 300), (940, 420), (0, 0, 180), -1)
                            cv2.addWeighted(overlay, 0.5, annotated_frame, 0.5, 0, annotated_frame)
                            cv2.putText(annotated_frame, f"NO {target_str} DETECTED", (380, 370),
                                        cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 3, cv2.LINE_AA)

            # 위험 레벨에 따라 화면 상단에 눈에 띄는 배너 표시
            if danger_level == self.LEVEL_DANGER:
                cv2.rectangle(annotated_frame, (0, 0), (FRAME_W, 45), (0, 0, 180), -1)
                cv2.putText(annotated_frame, "!! DANGER: KNIFE NEAR PERSON !!",
                            (FRAME_W // 2 - 260, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9,
                            (255, 255, 255), 2, cv2.LINE_AA)
            elif danger_level == self.LEVEL_CAUTION:
                cv2.rectangle(annotated_frame, (0, 0), (FRAME_W, 45), (0, 140, 180), -1)
                cv2.putText(annotated_frame, "! CAUTION: KNIFE DETECTED, PERSON NOT VISIBLE !",
                            (FRAME_W // 2 - 340, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                            (0, 0, 0), 2, cv2.LINE_AA)

            # UI 레이아웃 요소 표시
            cv2.putText(annotated_frame, "● REC  CAM-01", (1030, 50),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2, cv2.LINE_AA)
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cv2.putText(annotated_frame, now_str, (15, 705),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 1, cv2.LINE_AA)
            cv2.drawMarker(annotated_frame, (CENTER_X, CENTER_Y), (255, 0, 255),
                           cv2.MARKER_CROSS, 24, 2)

            rgb_image = cv2.cvtColor(annotated_frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            # .copy()로 버퍼를 QImage가 직접 소유하도록 함 (스레드 간 큐드 시그널 안전성 확보)
            q_img = QImage(rgb_image.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()

            self.frame_signal.emit(q_img)
            self.status_signal.emit(fps, self.pan_angle, self.tilt_angle, danger_level)
            self.msleep(10)

        if HW_AVAILABLE:
            picam2.stop()
            if self.kit:
                self.kit.servo[0].angle = 90
                self.kit.servo[1].angle = 90
        else:
            cap.release()

    def stop(self):
        self.running = False
        self.wait()
