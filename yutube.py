import sys
import os
import requests
import yt_dlp
from PyQt5.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, 
                             QLineEdit, QPushButton, QLabel, QMessageBox, QProgressBar)
from PyQt5.QtGui import QPixmap, QImage, QFont
from PyQt5.QtCore import Qt, QThread, pyqtSignal

# --- 다운로드 작업을 담당하는 쓰레드 (화면 멈춤 방지) ---
class DownloadThread(QThread):
    finished_signal = pyqtSignal(str) # 완료 시 메시지 전달
    
    def __init__(self, url):
        super().__init__()
        self.url = url

    def run(self):
        try:
            # 다운로드 옵션 설정
            ydl_opts = {
                'format': 'best',  # 합칠 필요 없는 단일 파일 중 최고 화질(보통 720p)
                'outtmpl': '%(title)s.%(ext)s',
                'noplaylist': True,
                }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([self.url])
            self.finished_signal.emit("다운로드 완료! 파일이 저장되었습니다.")
        except Exception as e:
            self.finished_signal.emit(f"에러 발생: {str(e)}")

# --- 메인 윈도우 클래스 ---
class YouTubeApp(QWidget):
    def __init__(self):
        super().__init__()
        self.initUI()
        self.video_info = None # 영상 정보를 담을 변수

    def initUI(self):
        # 윈도우 설정
        self.setWindowTitle('나만의 유튜브 다운로더')
        self.setGeometry(300, 300, 500, 600)

        # 전체 레이아웃 (수직 정렬)
        layout = QVBoxLayout()

        # 1. 상단: 링크 입력 및 조회 버튼
        input_layout = QHBoxLayout()
        self.url_input = QLineEdit()
        self.url_input.setPlaceholderText("여기에 유튜브 링크를 붙여넣으세요")
        self.search_btn = QPushButton("조회")
        self.search_btn.clicked.connect(self.search_video)
        
        input_layout.addWidget(self.url_input)
        input_layout.addWidget(self.search_btn)
        layout.addLayout(input_layout)

        # 2. 중간: 정보 표시 영역
        self.thumbnail_label = QLabel("썸네일이 여기에 표시됩니다")
        self.thumbnail_label.setAlignment(Qt.AlignCenter)
        self.thumbnail_label.setMinimumHeight(200)
        self.thumbnail_label.setStyleSheet("border: 1px solid #ccc; background-color: #f0f0f0;")
        layout.addWidget(self.thumbnail_label)

        # 제목
        self.title_label = QLabel("-")
        self.title_label.setFont(QFont("Arial", 12, QFont.Bold))
        self.title_label.setWordWrap(True) # 긴 제목 줄바꿈
        self.title_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.title_label)

        # 조회수 및 좋아요
        self.stats_label = QLabel("조회수: - | 좋아요: -")
        self.stats_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.stats_label)

        layout.addStretch() # 빈 공간 채우기

        # 3. 하단: 상태 메시지 및 다운로드 버튼
        self.status_label = QLabel("준비")
        self.status_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.status_label)

        self.download_btn = QPushButton("다운로드 시작")
        self.download_btn.setFixedHeight(50)
        self.download_btn.setStyleSheet("background-color: #ff0000; color: white; font-weight: bold; font-size: 16px;")
        self.download_btn.setEnabled(False) # 조회 전에는 비활성화
        self.download_btn.clicked.connect(self.start_download)
        layout.addWidget(self.download_btn)

        self.setLayout(layout)

    def search_video(self):
        url = self.url_input.text().strip()
        if not url:
            QMessageBox.warning(self, "경고", "링크를 입력해주세요.")
            return

        self.status_label.setText("정보를 가져오는 중...")
        QApplication.processEvents() # 화면 갱신

        try:
            # yt-dlp로 정보 추출 (다운로드는 안 함)
            ydl_opts = {'quiet': True, 'no_warnings': True}
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
            
            self.video_info = info
            self.update_ui_with_info(info)
            self.status_label.setText("영상 정보를 불러왔습니다.")
            self.download_btn.setEnabled(True) # 다운로드 버튼 활성화

        except Exception as e:
            self.status_label.setText("정보 불러오기 실패")
            QMessageBox.critical(self, "에러", f"영상을 찾을 수 없습니다.\n{e}")

    def update_ui_with_info(self, info):
        # 1. 텍스트 정보 업데이트
        title = info.get('title', '제목 없음')
        view_count = info.get('view_count', 0)
        like_count = info.get('like_count', 0)

        self.title_label.setText(title)
        self.stats_label.setText(f"조회수: {view_count:,}회 | 좋아요: {like_count:,}개")

        # 2. 썸네일 이미지 업데이트
        thumbnail_url = info.get('thumbnail')
        if thumbnail_url:
            try:
                image_data = requests.get(thumbnail_url).content
                image = QImage()
                image.loadFromData(image_data)
                pixmap = QPixmap(image)
                # 썸네일 크기 조절 (너비에 맞춤)
                scaled_pixmap = pixmap.scaledToWidth(450, Qt.SmoothTransformation)
                self.thumbnail_label.setPixmap(scaled_pixmap)
            except:
                self.thumbnail_label.setText("썸네일 로드 실패")

    def start_download(self):
        if not self.video_info:
            return

        url = self.url_input.text().strip()
        self.status_label.setText("다운로드 진행 중... (잠시만 기다려주세요)")
        self.download_btn.setEnabled(False) # 중복 클릭 방지
        self.search_btn.setEnabled(False)

        # 쓰레드 시작
        self.thread = DownloadThread(url)
        self.thread.finished_signal.connect(self.download_finished)
        self.thread.start()

    def download_finished(self, message):
        self.status_label.setText(message)
        self.download_btn.setEnabled(True)
        self.search_btn.setEnabled(True)
        
        # 완료 메시지 박스
        if "에러" in message:
            QMessageBox.warning(self, "다운로드 실패", message)
        else:
            QMessageBox.information(self, "완료", message)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    ex = YouTubeApp()
    ex.show()
    sys.exit(app.exec_())