# CCTV Object Tracking Project

CCTV 영상 기반의 객체 추적(Tracking) 및 PID 제어 시스템 프로젝트입니다.

---
## 프로젝트 목표
* 딥러닝 기반 객체 추적 및 분석 알고리즘 구현
* 실시간 위험 감지 시스템 구축
* PID 알고리즘을 통한 정밀 제어 구현
* 영상 처리 최적화

## 주제 선정 이유
* 빠른 초기 대응으로 골든 타임 확보가 가능한 AI시스템의 필요성
* 향후 자동 신고 기능과의 연계 가능성

## 주요 파일 및 기능

* **`main.py`**: 프로젝트 실행을 위한 메인 엔트리 포인트
* **`cctv_gui.py`**: CCTV 영상 출력 및 UI 화면을 담당하는 GUI 모듈
* **`tracking.py`**: 영상 내 타겟 객체를 탐지하고 추적(Tracking)하는 로직
* **`pid.py`**: 객체 위치 추적에 따른 위치 보정 및 PID 제어(Proportional-Integral-Derivative) 계산 모듈

---

## Team
* Members
  
  | Name | ROLE |
  | --- | --- |
  |고승환| 데이터 수집 및 라벨링 <br> YOLO 기반 흉기 감지 모델 구현 <br> PySide6 기반 인터페이스 구현 |
  |고명하| 데이터 수집 및 라벨링 <br> 라즈베리5기반 하드웨어 구현 |

## 개발환경

| <img src="https://github.com/user-attachments/assets/7257a958-0744-4cce-993d-581e430f33c5" width="140"><br>**Python** | <img src="https://github.com/user-attachments/assets/19e2c328-1b8f-4bc8-b1af-df7ab49c042d" width="140"><br>**YOLOv11** | <img src="https://github.com/user-attachments/assets/df2251e4-3cd7-4ae6-a9c9-27b616eb6240" width="140"><br>**OpenCV** | <img src="https://github.com/user-attachments/assets/24924b5e-2daa-4139-9ddf-56d757df4174" width="140"><br>**NVIDIA CUDA** | <img src="https://github.com/user-attachments/assets/f1403458-9d97-4c2c-ba74-1bcbb05d88b0" width="140"><br>**PySide6** |
| :---: | :---: | :---: | :---: | :---: |
| 메인 개발 언어 | 객체 탐지 모델 | 실시간 영상 처리 | GPU 연산 가속 | GUI 인터페이스 |

<br>

## 개발환경 - 하드웨어

| <img src="https://github.com/user-attachments/assets/018f8cc7-7d35-4b20-be4d-faea03704b4d" width="140"><br>**RTX 4060** | <img src="https://github.com/user-attachments/assets/9701679e-326e-4e3c-875a-29f853a521ab" width="140"><br>**Pi Camera v2** | <img src="https://github.com/user-attachments/assets/fe538a30-33a0-498c-a128-aa3e9378f6c0" width="140"><br>**PCA9685** |
| :---: | :---: | :---: |
| 그래픽 카드 (GPU) | 실시간 영상 입력 카메라 | PWM 서보 드라이버 모듈 |

| <img src="https://github.com/user-attachments/assets/00705b96-d0f1-4308-86e0-4d2a35156a48" width="140"><br>**MG996R** | <img src="https://github.com/user-attachments/assets/426de840-1286-4273-af8f-3689781f7c6a" width="140"><br>**TBS-K20** |
| :---: | :---: |
| 디지털 서보 모터 | 고풍량 서보 모터 |

## 시스템 구성
<img width="690" height="320" alt="image" src="https://github.com/user-attachments/assets/dd5e099d-76e3-4d9b-bf83-679e43965e18" />

## Clone code

```bash
git clone https://github.com/gosh020401-prog/CCTV-Object-Tracking-Project.git
```

## Prerequite
```bash
python -m venv myenv
source myenv/bin/activate  # Windows: myenv\Scripts\activate
pip install ultralytics opencv-python pca9685
```
## Step to run
```bash
python main.py
```
## output
<img width="2028" height="1380" alt="작동영상22" src="https://github.com/user-attachments/assets/f938f1d3-a55f-412d-afa4-7a6bef4669e0" />

## ⚙️ 시스템 동작 방식

본 시스템은 영상 입력 및 흉기/사람 검출 → 위치 추적 및 PID 제어 계산 → 카메라 팬/틸트(Pan/Tilt) 모터 제어의 순서로 동작합니다.

### 1. 영상 입력 및 객체 검출
 * Pi Camera v2를 통해 실시간 영상(CSI-2)을 입력받습니다.
 * YOLOv11n 모델을 활용해 매 프레임에서 흉기(Knife) 및 사람(Person) 객체를 검출합니다.
 * 검출된 객체의 Bounding Box 좌표 및 Confidence Score 데이터를 받아옵니다.

### 2. Target 위치 추적 및 PID 제어
 * 화면 중앙(Target Point)과 검출된 흉기/사람 객체 중심 좌표 간의 위치 오차(Error)를 계산합니다.
 * PID 제어 알고리즘을 적용하여 오차를 최소화하기 위한 서보모터 제어값(Pan, Tilt)을 실시간으로 산출합니다.

### 3. PWM 신호 전송 및 모터 자동 추적
 * I2C 통신(GPIO 2, 3)을 통해 PWM 제어 모듈(PCA9685)로 제어 신호를 전달합니다.
 * 2축 서보모터(MG996R - Pan / TBS-K20 - Tilt)를 구동하여 카메라가 타깃 객체를 연속적으로 자동 추적합니다.

### 4. PySide6 관제 UI 및 이벤트 로그
 * PySide6 기반 모니터링 인터페이스를 통해 실시간 CCTV 영상 및 추적 좌표(Pan/Tilt 각도)를 시각화합니다.
 * 위험 객체 감지 시 이벤트 로그(Detection Event Logs)에 감지 시간 및 상태 정보(CAUTION/NORMAL)를 즉시 기록합니다.

---

## 프로젝트 결과

* YOLOv11n 기반 실시간 흉기 및 사람 객체 탐지 알고리즘 구현
* PID 제어 알고리즘 연동을 통한 팬/틸트(Pan/Tilt) 2축 카메라 자동 추적 메커니즘 구축
* 온디바이스(Raspberry Pi 5) 환경에서의 실시간 영상 처리 최적화 완료
* PySide6 기반 사용자 관제 및 이벤트 로깅 GUI 개발 완료

---

## 기대효과

* 사회적 효과: 무차별 흉기 난동 시 초기 대응 골든타임 확보 및 치안 체감도 향상
* 기술적 효과: 야간 및 조명 변화 환경에서도 24시간 안정적인 자동 감지·추적
* 경제적 효과: 관제 요원의 피로도 대폭 감소 및 인적 실수 보완

## 시행착오 및 해결방안 (Troubleshooting)

| 시행착오 | 원인 | 해결방안 |
| :--- | :--- | :--- |
| **서보모터 동작 불량** | 외부 전원 공급 불균형 및 전압 문제 | 외부전압원 추가 및 DC 컨버터 적용으로 안정적인 전원 공급[cite: 1] |
| **PWM 신호 불안정 및 모터 튀어짐** | 모터 신호 제어 시 주파수 및 타이밍 미세 오차 발생 | PCA9685 PWM 모듈 도입 및 PID 제어 알고리즘 적용을 통한 위치 오차 최소화[cite: 1] |
| **흉기 인식률 및 탐지 정확도 저하** | 오픈 데이터셋만으로는 특정 흉기/손 모양 탐지 한계 | 데이터 직접 촬영 및 추가 수집 후 Custom 라벨링을 진행하여 데이터셋 개선[cite: 1] |

<br>

## 개발 후기

프로젝트 진행 과정에서 서보모터 전원 문제, PWM 신호 불안정, 흉기 인식 정확도 개선 등 여러 기술적 어려움에 직면했지만, PID 제어 도입과 직접 라벨링한 데이터셋 구축을 통해 성공적으로 해결할 수 있었습니다. 온디바이스 AI 환경에서의 실시간 비전 알고리즘 구현과 하드웨어 제어를 직접 융합해 보며 실무 역량을 크게 끌어올린 뜻깊은 프로젝트였습니다.









