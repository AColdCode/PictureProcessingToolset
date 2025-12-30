# 长图转视频
import os
import subprocess
import sys
from os import remove
import tempfile
import time
from PIL import Image, ImageFont, ImageDraw
from PySide6.QtGui import QStandardItemModel, QStandardItem
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QApplication, QFileDialog, QWidget, QColorDialog

from ClickableLabel import ClickableLabel
from threads import ImageToVideoThread

loader = QUiLoader()
loader.registerCustomWidget(ClickableLabel)  # 注册自定义组件

class ImageToVideo(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        # 从文件中加载 UI
        ui_file_path = sys._MEIPASS + '/imageToVideo.ui'
        self.ui = loader.load(ui_file_path, None)
        # self.ui = loader.load("ui/imageToVideo.ui", None)

        # 选择的图片路径
        self.img_paths = []
        # 音频路径
        self.audio_paths = []
        # 文字颜色
        self.text_color = [255, 255, 255]
        # 文字描边颜色
        self.text_outline_color = [0, 0, 0]
        # 文字字体
        self.font = "msyh.ttc"
        # 转化后每个视频时长
        self.image_durations = []
        # 总时长
        self.total_duration = 0
        # 当前转换图片
        self.current_index = 0
        # 总进度
        self.total_progress = 0
        # 每个视频帧数
        self.frame_counts = []
        # 所有视频总帧数
        self.total_frame_count = 0
        # 图片转视频线程
        self.imageToVideoThread = None
        # 滤镜类型
        self.fliter_type = 0

        # 连接信号与槽
        self.ui.output_path_btn.clicked.connect(self.output_path_btn_clicked)
        self.ui.selectImg_btn.clicked.connect(self.selectImg_btn_clicked)
        self.ui.enable_audio.stateChanged.connect(self.enable_audio_stateChanged)
        self.ui.select_audio_dir.clicked.connect(self.select_audio_dir)
        self.ui.text_color_btn.clicked.connect(self.select_text_color)
        self.ui.text_outline_color_btn.clicked.connect(self.select_text_outline_color)
        self.ui.start_convert.clicked.connect(self.start_convert)
        self.ui.platform_combox.currentIndexChanged.connect(self.set_widthAndHeight)
        self.ui.width_spin.valueChanged.connect(self.get_timeAndshow)
        self.ui.roll_speed_spin.valueChanged.connect(self.get_timeAndshow)
        self.ui.filter_combox.currentIndexChanged.connect(self.select_filter)

        # 初始化
        self.ui.sub_bar.setVisible(False)
        self.ui.main_bar.setVisible(False)

    def output_path_btn_clicked(self):
        """选择输出文件夹"""
        dir_path = QFileDialog.getExistingDirectory(self, "Select Directory", "", QFileDialog.ShowDirsOnly)
        if dir_path:
            self.ui.output_textEdit.setText(dir_path)

    def selectImg_btn_clicked(self):
        """选择图片（可多张图片）"""
        img_paths, _ = QFileDialog.getOpenFileNames(self, "Select Images", "", "Image Files (*.png *.jpg *.jpeg *.bmp)")
        if img_paths:
            self.img_paths = img_paths
            model = QStandardItemModel()
            for i, path in enumerate(img_paths):
                img_name = os.path.basename(path)
                item = QStandardItem(f"{i + 1}. {img_name}")
                item.setEditable(False)
                model.appendRow(item)
            self.ui.imgPath_view.setModel(model)
            self.ui.imgPath_view.setCurrentIndex(model.index(0, 0))
            self.ui.imgPath_view.selectionModel().currentChanged.connect(self.set_time)
            self.calculation_duration()
            self.set_time()
            self.ui.start_convert.setStyleSheet("color: rgb(255, 255, 255); background-color: rgb(52, 116, 255);")
            self.ui.start_convert.setEnabled(True)

    def enable_audio_stateChanged(self):
        """是否选择音频改变"""
        if self.ui.enable_audio.isChecked():
            self.ui.loop_audio.setEnabled(True)
            self.ui.select_audio_dir.setEnabled(True)
            self.ui.select_audio_dir.setStyleSheet("color: rgb(255, 255, 255); background-color: rgb(52, 116, 255);")
        else:
            self.ui.loop_audio.setEnabled(False)
            self.ui.select_audio_dir.setEnabled(False)
            self.ui.select_audio_dir.setStyleSheet("color: rgb(100, 100, 100); background-color: rgb(204, 204, 204);")

    def select_audio_dir(self):
        """选择音频文件夹"""
        dir_path = QFileDialog.getExistingDirectory(self, "Select Audio Directory", "", QFileDialog.ShowDirsOnly)
        if dir_path:
            self.audio_paths.clear()
            for audio_file in os.listdir(dir_path):
                if audio_file.endswith(('.mp3', '.wav')):
                    self.audio_paths.append(os.path.join(dir_path, audio_file))
            self.ui.audio_dir.setText(dir_path)
            self.ui.audio_count.setText(f"导入音频数量: {len(self.audio_paths)}")

    def select_text_color(self):
        """选择文字颜色"""
        color = QColorDialog.getColor()
        if color.isValid():
            self.text_color = [color.red(), color.green(), color.blue()]
            self.ui.text_color_btn.setStyleSheet(f"background-color: {color.name()}")


    def select_text_outline_color(self):
        """选择文字描边颜色"""
        color = QColorDialog.getColor()
        if color.isValid():
            self.text_outline_color = [color.red(), color.green(), color.blue()]
            self.ui.text_outline_color_btn.setStyleSheet(f"background-color: {color.name()}")

    def start_convert(self):
        """开始转换"""
        if len(self.img_paths) == 0:
            return
        output_dir = self.ui.output_textEdit.toPlainText()
        if not output_dir:
            output_dir = os.path.dirname(self.img_paths[0]) + '/output_video'
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
        self.output_dir = output_dir
        self.calculation_duration()
        self.current_index = 0
        width = self.ui.width_spin.value()
        height = self.ui.height_spin.value()
        text_images = []
        if self.ui.show_title.isChecked():
            for img_path in self.img_paths:
                txt = Image.new("RGBA", (width, height), (0, 0, 0, 0))  # 创建一个透明的图层
                # 设置字体
                font = ImageFont.truetype(self.font, self.ui.word_px.value())
                # 创建一个ImageDraw对象
                draw = ImageDraw.Draw(txt)
                text_color = (self.text_color[0], self.text_color[1], self.text_color[2])
                outline_color = (self.text_outline_color[0], self.text_outline_color[1], self.text_outline_color[2])
                image_name = os.path.basename(img_path)
                text = os.path.splitext(image_name)[0]
                if self.ui.text_lineEdit.text() != "":
                    text = self.ui.text_lineEdit.text()
                bbox = font.getbbox(text)
                # 计算宽度和高度
                text_width = bbox[2] - bbox[0]  # right - left
                text_height = bbox[3] - bbox[1]  # bottom - top
                text_position = ((width - text_width) // 2, (height - text_height) // 2)

                # 创建一个比文字框稍大一点的矩形
                background_color = (162, 162, 162, 128)  # 半透明白色背景
                background_position = (text_position[0] - 50, text_position[1] - 50)  # 矩形位置，比文字框稍大
                background_size = (text_width + 100, text_height + 100)  # 矩形大小，比文字框稍大

                # 绘制矩形背景
                draw.rectangle([background_position, (
                background_position[0] + background_size[0], background_position[1] + background_size[1])],
                               fill=background_color)

                # 绘制带有描边的文字
                draw.text((text_position[0] - 2, text_position[1] - 2), text, font=font, fill=outline_color)  # 上左描边
                draw.text((text_position[0] + 2, text_position[1] - 2), text, font=font, fill=outline_color)  # 上右描边
                draw.text((text_position[0] - 2, text_position[1] + 2), text, font=font, fill=outline_color)  # 下左描边
                draw.text((text_position[0] + 2, text_position[1] + 2), text, font=font, fill=outline_color)  # 下右描边
                # 绘制文字（填充颜色）
                draw.text(text_position, text, font=font, fill=text_color)
                text_images.append(txt)
        txt_show_time = self.ui.show_time.value()
        if self.ui.enable_audio.isChecked and len(self.audio_paths) != 0:
            self.imageToVideoThread = ImageToVideoThread(self.img_paths, height,
                                                         int(self.ui.fps_combox.currentText()),
                                                         width, self.ui.roll_speed_spin.value(),
                                                         output_dir, self.fliter_type, self.ui.maxtime_spin.value(),
                                                         self.audio_paths, self.ui.loop_audio.isChecked, text_images, txt_show_time, self)
            self.imageToVideoThread.refresh_sub_bar.connect(self.refresh_bar)
            self.imageToVideoThread.audio_progress_finished.connect(self.audio_progress_finished)
        else:
            self.imageToVideoThread = ImageToVideoThread(self.img_paths, height,
                                                         int(self.ui.fps_combox.currentText()),
                                                         width, self.ui.roll_speed_spin.value(),
                                                         output_dir, self.fliter_type, self.ui.maxtime_spin.value(), None, False, text_images, txt_show_time, self)
            self.imageToVideoThread.refresh_sub_bar.connect(self.refresh_bar_)
        self.imageToVideoThread.finished.connect(self.finish_convert)
        self.imageToVideoThread.start()
        image_name = os.path.basename(self.img_paths[self.current_index])
        only_name = os.path.splitext(image_name)[0]
        self.ui.hint_label.setText(f"(1/{len(self.img_paths)}){image_name}->{only_name}.mp4")
        self.ui.hint_label.setVisible(True)
        self.ui.sub_bar.setVisible(True)
        self.ui.sub_bar.setValue(0)
        self.ui.main_bar.setVisible(True)
        self.ui.main_bar.setValue(0)

    def set_widthAndHeight(self):
        """设置宽高"""
        index = self.ui.platform_combox.currentIndex()
        if index == 1 or index == 4 or index == 7:
            self.ui.width_spin.setValue(1920)
            self.ui.height_spin.setValue(1080)
        elif index == 2 or index == 3:
            self.ui.width_spin.setValue(1080)
            self.ui.height_spin.setValue(1920)
        elif index == 5:
            self.ui.width_spin.setValue(1080)
            self.ui.height_spin.setValue(1350)
        elif index == 6:
            self.ui.width_spin.setValue(1080)
            self.ui.height_spin.setValue(1080)

    def get_timeAndshow(self):
        """重新计算时间并显示"""
        self.calculation_duration()
        self.set_time()

    def select_filter(self):
        """选择滤镜"""
        index = self.ui.filter_combox.currentIndex()
        if index == 1 or index == 2 or index == 3:
            self.fliter_type = index + 5
        elif index == 4:
            self.fliter_type = 2
        elif index == 5:
            self.fliter_type = 1
        elif index == 6 or index == 7:
            self.fliter_type = index - 3
        else:
            self.fliter_type = 0


    def calculation_duration(self):
        """计算视频时长"""
        if len(self.img_paths) == 0:
            return
        self.image_durations.clear()
        self.total_duration = 0
        self.frame_counts.clear()
        self.total_frame_count = 0
        fps = int(self.ui.fps_combox.currentText())
        for i, path in enumerate(self.img_paths):
            image = Image.open(path)
            height = image.height * self.ui.width_spin.value() / image.width
            duration = height / self.ui.roll_speed_spin.value()
            fps_ = int(duration * fps)
            duration = round(duration, 1)
            self.image_durations.append(duration)
            self.frame_counts.append(fps_)
            self.total_frame_count += fps_
            self.total_duration += duration

    def refresh_bar_(self, num):
        """更新进度条(不加音频)"""
        self.ui.sub_bar.setValue(num / self.frame_counts[self.current_index] * 100)
        main_value = self.current_index * 100 / len(self.img_paths) + (num / self.frame_counts[self.current_index] * 100) / len(self.img_paths)
        self.ui.main_bar.setValue(main_value)
        if num == self.frame_counts[self.current_index]:
            self.current_index += 1
            if self.current_index < len(self.img_paths):
                image_name = os.path.basename(self.img_paths[self.current_index])
                only_name = os.path.splitext(image_name)[0]
                self.ui.hint_label.setText(f"（{self.current_index + 1}/{len(self.img_paths)}）{image_name}->{only_name}.mp4")
                self.ui.sub_bar.setValue(0)

    def refresh_bar(self, num):
        """更新进度条（加音频）"""
        self.ui.sub_bar.setValue(num / self.frame_counts[self.current_index] * 99)
        main_value = self.current_index * 100 / len(self.img_paths) + (num / self.frame_counts[self.current_index] * 100) / len(self.img_paths)
        self.ui.main_bar.setValue(main_value)

    def audio_progress_finished(self):
        self.ui.sub_bar.setValue(100)
        main_value = self.ui.main_bar.value() + 1
        self.ui.main_bar.setValue(main_value)
        self.current_index += 1
        if self.current_index < len(self.img_paths):
            image_name = os.path.basename(self.img_paths[self.current_index])
            only_name = os.path.splitext(image_name)[0]
            self.ui.hint_label.setText(f"（{self.current_index + 1}/{len(self.img_paths)}）{image_name}->{only_name}.mp4")
            self.ui.sub_bar.setValue(0)


    def finish_convert(self):
        self.ui.hint_label.setVisible(False)
        self.ui.sub_bar.setVisible(False)
        self.ui.main_bar.setVisible(False)
        self.total_progress = 0
        self.current_index = 0
        self.ui.output_textEdit.setPlainText(self.output_dir)
        if os.name == 'nt':  # 如果是Windows系统
            os.startfile(self.output_dir)
        # 在macOS和Linux上打开目录
        elif os.name == 'posix':  # 如果是Unix/Linux系统
            subprocess.run(['open', self.output_dir])
        else:
            print("Unsupported operating system.")
        temp_dir = tempfile.gettempdir()
        video_path = temp_dir + '/scrolling_video.avi'
        if os.path.exists(video_path):
            try:
                os.remove(video_path)
            except PermissionError:
                pass

    def set_time(self):
        time = self.image_durations[self.ui.imgPath_view.currentIndex().row()]
        maxtime = self.ui.maxtime_spin.value()
        text = f"{time}秒"
        if time > maxtime:
            text = f"{time}秒（将截断至{maxtime}秒）"
        self.ui.time_label.setText(text)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = ImageToVideo()
    window.ui.show()
    sys.exit(app.exec())
