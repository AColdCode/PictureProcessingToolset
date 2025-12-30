import os
import subprocess
import sys
import time

import cv2
import numpy as np
from PIL import Image, ImageQt, ImageFont, ImageDraw
from PySide6.QtCore import QEvent
from PySide6.QtGui import QPixmap, Qt
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QWidget, QApplication, QFileDialog, QColorDialog, QLabel

import filters
from ClickableLabel import ClickableLabel
from imageViewer import ImageViewer
from threads import BgComposeThread

loader = QUiLoader()
loader.registerCustomWidget(ClickableLabel)  # 注册自定义组件


class BgImgCompose(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        ui_path = sys._MEIPASS + '/bgImgCompose.ui'
        self.ui = loader.load(ui_path, None)
        # self.ui = loader.load(r"ui\bgImgCompose.ui", None)

        # 背景图片路径
        self.bg_path = ""
        # 背景图片
        self.bg_img = None
        # 背景颜色
        self.bg_color = (255, 255, 255)
        # 滤镜类型
        self.filter_type = 0
        # 合成图片集
        self.compose_img_list = []
        # 合成图片所在文件夹
        self.compose_img_dir = ""
        # 自由变换图层
        self.imageViewer = None
        # 展示图
        self.show_image = None
        # 水印颜色
        self.mark_color = (0, 0, 0)
        # 水印字体
        self.font = "msyh.ttc"
        # 水印内容
        self.mark_text = ""
        # 水印位置
        self.mark_pos = "左上"
        # 水印层
        self.mark_layer = QLabel(self.ui.preview_group)
        # 让QLabel具有鼠标穿透效果
        self.mark_layer.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.mark_layer.setAlignment(Qt.AlignCenter)
        # 展示标签的数据
        self.lab_width = 0
        self.lab_height = 0
        self.lab_x = 21
        self.lab_y = 50
        # 水印图片
        self.txt = None
        # 保存线程
        self.bgComposeThread = None
        # 记录保存数量
        self.total_num = 0
        self.current_num = 0
        # 输出目录
        self.dir_path = ""

        # 信号槽连接
        self.ui.import_bg_btn.clicked.connect(self.import_bg)
        self.ui.select_output_path.clicked.connect(self.select_output_path)
        self.ui.scale_comboBox.currentIndexChanged.connect(self.scale_comboBox_changed)
        self.ui.width_spin.valueChanged.connect(self.ratio_changed)
        self.ui.height_spin.valueChanged.connect(self.ratio_changed)
        self.ui.bg_color_btn.clicked.connect(self.choose_bg_color)
        self.ui.transparent_check.clicked.connect(self.flush_bg_img)
        self.ui.filter_comboBox.currentIndexChanged.connect(self.filter_comboBox_changed)
        self.ui.filter_spin.valueChanged.connect(self.filter_spin_changed)
        self.ui.importComposeImages.clicked.connect(self.importComposeImages)
        self.ui.add_mark_btn.clicked.connect(self.add_mark)
        self.ui.mark_color_btn.clicked.connect(self.choose_mark_color)
        self.ui.output_btn.clicked.connect(self.output)

        # 初始化
        self.ui.merge_bar.setVisible(False)
        self.ui.back_label.setVisible(False)

        # 安装过滤器
        self.ui.installEventFilter(self)
        self.ui.back_label.installEventFilter(self)

    def import_bg(self):
        """导入背景图片"""
        pathfile, _ = QFileDialog.getOpenFileName(self, "选择文件", "", "图片文件(*.jpg *.png)")
        if pathfile:
            self.bg_path = pathfile
            self.ui.hint_label.setText("请选择要合成的图片")
            self.flush_bg_img()
            self.ui.importComposeImages.setEnabled(True)
            self.ui.importComposeImages.setStyleSheet("color: rgb(255, 255, 255); background-color: rgb(52, 116, 255);")

    def select_output_path(self):
        """选择输出路径"""
        path = QFileDialog.getExistingDirectory(self, "选择文件夹", "")
        if path:
            self.ui.output_path.setText(path)

    def scale_comboBox_changed(self):
        """选择图片比例"""
        scale = self.ui.scale_comboBox.currentText()
        width = self.ui.width_spin.value()
        height = self.ui.height_spin.value()
        if scale == "1:1":
            self.ui.height_spin.setValue(width)
        elif scale == "4:3":
            self.ui.height_spin.setValue(width * 3 / 4)
        elif scale == "16:9":
            if width * 9 / 16 < 600:
                self.ui.width_spin.setValue(height * 16 / 9)
            else:
                self.ui.height_spin.setValue(width * 9 / 16)
        elif scale == "9:16":
            if width * 16 / 9 > 4000:
                self.ui.width_spin.setValue(height * 9 / 16)
            else:
                self.ui.height_spin.setValue(width * 16 / 9)
        elif scale == "3:4":
            if width * 4 / 3 > 4000:
                self.ui.width_spin.setValue(height * 3 / 4)
            else:
                self.ui.height_spin.setValue(width * 4 / 3)
        self.flush_bg_img()
        self.show_mark()

    def ratio_changed(self):
        """分辨率改变"""
        self.ui.hint_label.setText(f"分辨率已更新为{self.ui.width_spin.value()}x{self.ui.height_spin.value()}")
        self.flush_bg_img()
        self.show_mark()

    def choose_bg_color(self):
        """选择背景颜色"""
        color = QColorDialog.getColor()
        if color.isValid():
            self.ui.bg_color_btn.setStyleSheet(f"background-color: {color.name()};")
            self.bg_color = color.getRgb()
            self.flush_bg_img()

    def filter_comboBox_changed(self):
        """选择滤镜"""
        self.filter_type = self.ui.filter_comboBox.currentIndex()
        if self.filter_type == 4 or self.filter_type == 5 or self.filter_type == 6:
            self.ui.filter_spin.setEnabled(True)
        else:
            self.ui.filter_spin.setEnabled(False)
        self.flush_bg_img()
        if self.imageViewer:
            self.imageViewer.add_filter(self.filter_type, self.ui.filter_spin.value() / 100)
            self.imageViewer.convert_image()

    def filter_spin_changed(self):
        """滤镜强度改变"""
        self.flush_bg_img()

    def importComposeImages(self):
        """导入图片文件夹"""
        if self.bg_path == "":
            return
        path = QFileDialog.getExistingDirectory(self, "选择文件夹", "")
        if path != "":
            self.compose_img_list.clear()
            for file in os.listdir(path):
                if file.endswith(".png") or file.endswith(".jpg") or file.endswith(".jpeg"):
                    self.compose_img_list.append(path + "/" + file)
            self.compose_img_dir = path
            self.ui.hint_label.setText(f"已加载{len(self.compose_img_list)}张图片，可拖动调整位置")
            self.add_compose_img()
            self.ui.output_btn.setEnabled(True)
            self.ui.output_btn.setStyleSheet("color: rgb(255, 255, 255); background-color: rgb(52, 116, 255);")

    def add_mark(self):
        """添加水印"""
        if self.bg_path == "" or self.ui.mark_line.text() == "":
            return
        self.mark_text = self.ui.mark_line.text()
        self.mark_pos = self.ui.mark_pos.currentText()
        self.show_mark()

    def choose_mark_color(self):
        """选择水印颜色"""
        color = QColorDialog.getColor()
        if color.isValid():
            self.mark_color = [color.red(), color.green(), color.blue()]
            self.ui.mark_color_btn.setStyleSheet(
                f"background-color: rgb({self.mark_color[0]}, {self.mark_color[1]}, {self.mark_color[2]});")

    def output(self):
        """输出合成结果"""
        if self.bg_path == "" or self.compose_img_list == []:
            return
        dir_path = self.ui.output_path.text()
        if dir_path:
            pass
        else:
            dir_path = os.path.dirname(self.compose_img_list[0]) + "/合成结果"
            if not os.path.exists(dir_path):
                os.makedirs(dir_path)
        if dir_path:
            self.ui.hint_label.setText("正在合成...")
            self.dir_path = dir_path
            gap_x = 0
            gap_y = 0
            lab_w_px = 0
            lab_h_px = 0
            if self.lab_width / self.ui.width_spin.value() >= self.lab_height / self.ui.height_spin.value():
                lab_h_px = self.ui.height_spin.value()
                lab_w_px = int(self.lab_width / self.lab_height * lab_h_px)
                gap_x = (lab_w_px - self.ui.width_spin.value()) / 2
            else:
                lab_w_px = self.ui.width_spin.value()
                lab_h_px = int(self.lab_height / self.lab_width * lab_w_px)
                gap_y = (lab_h_px - self.ui.height_spin.value()) / 2
            points = self.imageViewer.points.copy()
            scale_x = lab_w_px / self.lab_width
            scale_y = lab_h_px / self.lab_height
            for j in range(4):
                points[j] = np.array([points[j][0] * scale_x, points[j][1] * scale_y])
            img_x = self.imageViewer.pixmap_item.x() * scale_x - gap_x
            img_y = self.imageViewer.pixmap_item.y() * scale_y - gap_y
            self.bgComposeThread = BgComposeThread(self.bg_img, dir_path, self.compose_img_list, self.filter_type, self.ui.filter_spin.value() / 100, points, img_x, img_y, self.txt, self)
            self.total_num = len(self.compose_img_list)
            self.current_num = 0
            self.ui.merge_bar.setValue(0)
            self.ui.merge_bar.setVisible(True)
            self.bgComposeThread.bg_composed.connect(self.bg_composed)
            self.bgComposeThread.start()

    def bg_composed(self):
        self.current_num += 1
        self.ui.hint_label.setText(f"正在处理:{self.current_num}/{self.total_num}")
        self.ui.merge_bar.setValue(int(self.current_num / self.total_num * 100))
        if self.current_num == self.total_num:
            time.sleep(0.1)
            # 在Windows上打开目录
            if os.name == 'nt':  # 如果是Windows系统
                os.startfile(self.dir_path)
            # 在macOS和Linux上打开目录
            elif os.name == 'posix':  # 如果是Unix/Linux系统
                subprocess.run(['open', self.dir_path])
            else:
                print("Unsupported operating system.")
            self.ui.hint_label.setText(f"合成完成，输出到目录：{self.dir_path}")
            self.ui.merge_bar.setVisible(False)

    def flush_bg_img(self):
        """刷新背景图片"""
        if self.bg_path == "":
            return
        canvas_width, canvas_height = self.ui.width_spin.value(), self.ui.height_spin.value()
        transparency = 255
        if self.ui.transparent_check.isChecked():
            transparency = 0
        canvas = Image.new('RGBA', (canvas_width, canvas_height),
                           (self.bg_color[0], self.bg_color[1], self.bg_color[2], transparency))
        img = Image.open(self.bg_path)
        if img.size[0] * canvas_height <= img.size[1] * canvas_width:
            img = img.resize((int(canvas_height * img.size[0] / img.size[1]), canvas_height), Image.Resampling.LANCZOS)
        else:
            img = img.resize((canvas_width, int(canvas_width * img.size[1] / img.size[0])), Image.Resampling.LANCZOS)
        # 如果时透明背景就在合并前添加滤镜
        if transparency == 0:
            img = filters.add_filter(img, self.filter_type, self.ui.filter_spin.value() / 100)
            if img.mode != 'RGBA':
                img = img.convert('RGBA')
        canvas.paste(img, (int((canvas_width - img.size[0]) / 2), int((canvas_height - img.size[1]) / 2)))
        # 如果不是透明背景就在合并后添加滤镜
        if transparency:
            canvas = filters.add_filter(canvas, self.filter_type, self.ui.filter_spin.value() / 100)
            if canvas.mode != 'RGBA':
                canvas = canvas.convert('RGBA')
        self.bg_img = canvas

        self.ui.back_label.setVisible(True)
        lab_width, lab_height = self.ui.preview_group.width() - 40, self.ui.preview_group.height() - 60
        self.lab_width = lab_width
        self.lab_height = lab_height
        self.lab_x, self.lab_y = 21, 50
        self.ui.back_label.setFixedSize(lab_width, lab_height)
        if lab_width * canvas_height <= lab_height * canvas_width:
            img = canvas.resize((lab_width, int(lab_width * canvas_height / canvas_width)), Image.Resampling.LANCZOS)
        else:
            img = canvas.resize((int(lab_height * canvas_width / canvas_height), lab_height), Image.Resampling.LANCZOS)
        if transparency == 0:
            transparent_canvas = Image.new('RGBA', img.size, (255, 255, 255, 255))
            # transparent_img = Image.open(r"img\transparent.jpg")
            transparent_img = Image.open(sys._MEIPASS + '/transparent.jpg')
            # 表示透明的图片填充满透明画布
            cols = (transparent_canvas.height + transparent_img.height - 1) // transparent_img.height
            rows = (transparent_canvas.width + transparent_img.width - 1) // transparent_img.width
            for i in range(cols):
                for j in range(rows):
                    transparent_canvas.paste(transparent_img, (j * transparent_img.width, i * transparent_img.height))
            transparent_canvas.paste(img, (0, 0), img)
            img = transparent_canvas
        qim = ImageQt.ImageQt(img)  # 使用ImageQt模块将PIL Image转为QImage
        pixmap = QPixmap.fromImage(qim)  # 将QImage转换为QPixmap
        self.ui.back_label.setPixmap(pixmap)

    def add_compose_img(self):
        """显示一张要合成的图片"""
        if len(self.compose_img_list) == 0:
            return
        pil_image = Image.open(self.compose_img_list[0])
        self.show_image = np.array(pil_image)
        self.show_image = cv2.cvtColor(self.show_image, cv2.COLOR_RGB2BGRA)
        # self.show_image = cv2.cvtColor(self.show_image, cv2.COLOR_BGR2BGRA)  # 转换为BGRA格式
        if self.imageViewer:
            self.imageViewer.close()
            self.imageViewer = None
        self.imageViewer = ImageViewer(self.show_image, self.lab_width, self.lab_height, self.filter_type,
                                       self.ui.filter_spin.value() / 100, self.ui.preview_group)
        self.imageViewer.setGeometry(self.lab_x, self.lab_y, self.lab_width, self.lab_height)
        self.mark_layer.raise_()
        self.imageViewer.show()

    def show_mark(self):
        """显示水印"""
        if self.lab_width == 0:
            return
        w, h = self.ui.width_spin.value(), self.ui.height_spin.value()
        # 创建透明的水印层
        txt = Image.new("RGBA", (w, h), (0, 0, 0, 0))  # 创建一个透明的图层
        # 设置字体
        font = ImageFont.truetype(self.font, self.ui.mark_px.value())  # 使用 Arial 字体，大小为 30
        # 创建一个ImageDraw对象
        draw = ImageDraw.Draw(txt)

        # 设置水印文字颜色与透明度
        text_color = (self.mark_color[0], self.mark_color[1], self.mark_color[2],
                      int(self.ui.mark_opacity.value() * 255 / 100))

        bbox = font.getbbox(self.mark_text)
        # 计算宽度和高度
        text_width = bbox[2] - bbox[0]  # right - left
        text_height = bbox[3] - bbox[1]  # bottom - top

        # 计算文字位置
        position = (0, 0)
        if self.mark_pos == "左上":
            position = (max(int(170 - text_width / 2), 4), 170)
        elif self.mark_pos == "右上":
            position = (w - max(int(170 + text_width / 2), text_width + 4), 170)
        elif self.mark_pos == "左下":
            position = (max(170 - int(text_width / 2), 4), h - 170 - text_height)
        elif self.mark_pos == "右下":
            position = (
                w - max(int(170 + text_width / 2), text_width + 4), h - 170 - text_height)
        elif self.mark_pos == "中间":
            position = (int(w / 2 - text_width / 2), int(h / 2 - text_height / 2))
        # 添加文字水印
        draw.text(position, self.mark_text, font=font, fill=text_color)
        self.txt = txt
        lab_width, lab_height = self.lab_width, self.lab_height
        txt_width, txt_height = txt.size
        self.mark_layer.setGeometry(self.lab_x, self.lab_y, lab_width, lab_height)
        self.mark_layer.setFixedSize(lab_width, lab_height)
        if lab_width * txt_height <= lab_height * txt_width:
            img = txt.resize((lab_width, int(lab_width * txt_height / txt_width)), Image.Resampling.LANCZOS)
        else:
            img = txt.resize((int(lab_height * txt_width / txt_height), lab_height), Image.Resampling.LANCZOS)
        qim = ImageQt.ImageQt(img)  # 使用ImageQt模块将PIL Image转为QImage
        pixmap = QPixmap.fromImage(qim)  # 将QImage转换为QPixmap
        self.mark_layer.setPixmap(pixmap)

    def resizeEvent(self, event):
        """捕获大小改变事件"""
        self.lab_x, self.lab_y = self.ui.back_label.x(), self.ui.back_label.y()
        self.show_mark()
        if self.imageViewer:
            self.imageViewer.setGeometry(self.lab_x, self.lab_y, self.lab_width, self.lab_height)
        super().resizeEvent(event)  # 确保父类的事件处理也执行

    def eventFilter(self, watched, event):
        if watched == self.ui:
            if event.type() == QEvent.Type.Resize:
                self.resizeEvent(event)
        if watched == self.ui.back_label:
            if event.type() == QEvent.Type.Resize:
                if self.imageViewer:
                    self.imageViewer.update_size(self.ui.back_label.width(), self.ui.back_label.height())
                    self.imageViewer.setGeometry(self.lab_x, self.lab_y, self.ui.back_label.width(),
                                                 self.ui.back_label.height())
        return super().eventFilter(watched, event)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = BgImgCompose()
    window.ui.show()
    sys.exit(app.exec())
