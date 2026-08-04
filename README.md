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

| <img src="파이썬_이미지_주소" width="150"><br>**Python** | <img src="욜로11_이미지_주소" width="150"><br>**YOLOv11** | <img src="오픈씨브이_이미지_주소" width="150"><br>**OpenCV** | <img src="지피유_CUDA_이미지_주소" width="150"><br>**NVIDIA CUDA** |
| :---: | :---: | :---: | :---: |
| 메인 개발 언어 | 객체 탐지 모델 | 실시간 영상 처리 | GPU 연산 가속 |

<br>

## 개발환경 - 하드웨어

| <img src="지피유4060_이미지_주소" width="150"><br>**RTX 4060** | <img src="파이카메라_이미지_주소" width="150"><br>**Pi Camera v2** | <img src="PCA9685_이미지_주소" width="150"><br>**PCA9685** |
| :---: | :---: | :---: |
| 그래픽 카드 (GPU) | 실시간 영상 입력 카메라 | PWM 서보 드라이버 모듈 |

| <img src="MG996R_이미지_주소" width="150"><br>**MG996R** | <img src="TBS-K20_이미지_주소" width="150"><br>**TBS-K20** |
| :---: | :---: |
| 디지털 서보 모터 | 고풍량 서보 모터 |
