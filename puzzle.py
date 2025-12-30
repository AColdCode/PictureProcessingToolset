import os
import subprocess
import time

from PySide6.QtGui import QPixmap, Qt
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QWidget, QApplication, QFileDialog, QColorDialog
from PIL import Image, ImageFilter, ImageQt, ImageFont, ImageDraw
import sys

from ClickableLabel import ClickableLabel
from filters import add_filter, adjust_image_opacity
from threads import MergeThread

loader = QUiLoader()
loader.registerCustomWidget(ClickableLabel)  # 注册自定义组件


class Puzzle(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        # 从文件中加载 UI
        # ui_file_path = sys._MEIPASS + '/puzzle.ui'
        # self.ui = loader.load(ui_file_path, None)
        self.ui = loader.load("ui/puzzle.ui", None)

        # 是否左主右次？
        self.is_left_main = False
        # 主图数量
        self.main_count = 3
        # 图片路径容器
        self.images_path = []
        # 背景颜色rgba
        self.bg_color = (255, 255, 255, 255)
        # 滤镜类型
        self.filter_type = 0
        # 背景图片路径
        self.bg_image = ""
        # 水印颜色
        self.mark_color = (0, 0, 0)
        # 水印字体
        self.font = "msyh.ttc"
        # 水印内容
        self.mark_text = ""
        # 水印位置
        self.mark_pos = ""
        # 记录第一张图片的数据，避免重复计算
        self.sum_scale = -1
        self.sum_scale_hw = -1
        self.max_scale = -1
        self.sum_scale_ = -1
        self.max_scale_ = -1
        self.sum_scale_hw_ = -1
        # 总组数
        self.total_group = 0
        # 当前组数
        self.current_group = 0
        # 保存目录
        self.dir_path = ""
        # 合成线程集
        self.merge_threads = []

        # 连接信号与槽
        self.ui.import_btn.clicked.connect(self.import_btn_clicked)
        self.ui.merge_btn.clicked.connect(self.merge_btn_clicked)
        self.ui.choosepath_btn.clicked.connect(self.choosepath_btn_clicked)
        self.ui.layoutDir_combox.currentIndexChanged.connect(self.layoutDir_combox_changed)
        self.ui.mainCount_spinBox.valueChanged.connect(self.mainCount_spinBox_changed)
        self.ui.scale_comboBox.currentIndexChanged.connect(self.scale_comboBox_changed)
        self.ui.width_spin.valueChanged.connect(self.set_images)
        self.ui.height_spin.valueChanged.connect(self.set_images)
        self.ui.bgcolor_btn.clicked.connect(self.bgcolor_btn_clicked)
        self.ui.bg_group.buttonClicked.connect(self.bg_group_clicked)
        self.ui.filter_comboBox.currentIndexChanged.connect(self.filter_comboBox_changed)
        self.ui.filter_spin.valueChanged.connect(self.set_images)
        self.ui.main_spacing_spin.valueChanged.connect(self.set_images)
        self.ui.minor_spacing_spin.valueChanged.connect(self.set_images)
        self.ui.center_spacing_spin.valueChanged.connect(self.set_images)
        self.ui.outer_spacing_spin.valueChanged.connect(self.set_images)
        self.ui.bgimage_btn.clicked.connect(self.bgimage_btn_clicked)
        self.ui.bgDim_spin.valueChanged.connect(self.set_images)
        self.ui.bgOpacity_spin.valueChanged.connect(self.set_images)
        self.ui.add_mark_btn.clicked.connect(self.add_mark_btn_clicked)
        self.ui.mark_color_btn.clicked.connect(self.mark_color_btn_clicked)

        # 初始化
        self.ui.merge_bar.setVisible(False)

    def import_btn_clicked(self):
        """导入图片按钮点击事件"""
        # 打开文件夹，选择导入图片
        files, _ = QFileDialog.getOpenFileNames(self, "Select Images", "", "Images (*.png *.jpg *.jpeg *.bmp *.gif)")

        # 如果选择了文件，创建图片对象
        if files:
            self.images_path.clear()
            for file in files:
                self.images_path.append(file)
            self.set_images()
            self.ui.hint_label.setText(f"已导入{len(files)}张图片")

    def merge_btn_clicked(self):
        """合并图片按钮点击事件"""
        if len(self.images_path) == 0:
            return
        self.ui.hint_label.setText("正在合成:")
        self.ui.merge_bar.setVisible(True)
        self.ui.merge_bar.setValue(0)
        dir_path = self.ui.savepath_lineEdit.text()
        if dir_path:
            pass
        else:
            dir_path = os.path.dirname(self.images_path[0]) + "/拼图结果"
            if not os.path.exists(dir_path):
                os.makedirs(dir_path)

        if dir_path:
            self.dir_path = dir_path
            # 保存合成后的图像
            groups = (len(self.images_path) + self.main_count * self.main_count - 1) // (
                    self.main_count * self.main_count)
            self.total_group = groups

            groups = (len(self.images_path) + self.main_count * self.main_count - 1) // (
                    self.main_count * self.main_count)
            self.merge_threads.clear()
            for i in range(groups):
                image_size = [self.ui.width_spin.value(), self.ui.height_spin.value()]
                start = i * self.main_count * self.main_count
                end = min((i + 1) * self.main_count * self.main_count, len(self.images_path))
                mergeThread = MergeThread(i, self.images_path[start:end], image_size, self.main_count, self.is_left_main,
                                          self.bg_image, self.bg_color, self.filter_type, self.mark_text,
                                          self.font, self.mark_color, self.mark_pos, self.ui, self)
                mergeThread.start()
                mergeThread.merge_finished.connect(self.merge_finished)
                self.merge_threads.append(mergeThread)

    def merge_finished(self, images, index):
        """合并完成"""
        for j, image in enumerate(images):
            file_path = os.path.join(self.dir_path, f"merged_group{index + 1}_part{j + 1}.png")
            image.save(file_path)
        self.current_group += 1
        self.ui.merge_bar.setValue(int(self.current_group / self.total_group * 100))
        if self.current_group == self.total_group:
            time.sleep(0.1)
            self.current_group = 0
            self.total_group = 0
            # 在Windows上打开目录
            if os.name == 'nt':  # 如果是Windows系统
                os.startfile(self.dir_path)
            # 在macOS和Linux上打开目录
            elif os.name == 'posix':  # 如果是Unix/Linux系统
                subprocess.run(['open', self.dir_path])
            else:
                print("Unsupported operating system.")
            self.ui.hint_label.setText("合成成功")
            self.ui.merge_bar.setVisible(False)

    def choosepath_btn_clicked(self):
        """选择图片保存路径"""
        dir_path = QFileDialog.getExistingDirectory(self, "Select Directory", "", QFileDialog.ShowDirsOnly)
        if dir_path:
            self.ui.savepath_lineEdit.setText(dir_path)

    def layoutDir_combox_changed(self):
        """选择布局方式"""
        if self.ui.layoutDir_combox.currentText() == "左主右次":
            self.is_left_main = True
        else:
            self.is_left_main = False
        self.set_images()

    def mainCount_spinBox_changed(self):
        """选择主图数量"""
        self.main_count = self.ui.mainCount_spinBox.value()
        self.set_images()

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
        self.set_images()

    def bgcolor_btn_clicked(self):
        """选择背景颜色"""
        color = QColorDialog.getColor()
        if color.isValid():
            self.ui.bgcolor_btn.setStyleSheet(f"background-color: {color.name()};")
            self.bg_color = color.getRgb()
            self.set_images()

    def bg_group_clicked(self, button):
        """选择使用背景图片or颜色"""
        if button.objectName() == "bgcolor_radio":
            self.ui.bgcolor_btn.setEnabled(True)
            self.ui.bgimage_btn.setEnabled(False)
            self.ui.bgimage_btn.setStyleSheet(f"color: rgb(255, 255, 255); background-color: rgb(194, 192, 191);")
            self.ui.bgOpacity_spin.setEnabled(False)
            self.ui.bgDim_spin.setEnabled(False)
            self.set_images()
        else:
            self.ui.bgcolor_btn.setEnabled(False)
            self.ui.bgimage_btn.setEnabled(True)
            self.ui.bgimage_btn.setStyleSheet(f"color: rgb(255, 255, 255); background-color: rgb(52, 116, 255);")
            self.ui.bgOpacity_spin.setEnabled(True)
            self.ui.bgDim_spin.setEnabled(True)
            if self.bg_image:
                self.set_images()

    def filter_comboBox_changed(self):
        """选择滤镜"""
        self.filter_type = self.ui.filter_comboBox.currentIndex()
        if self.filter_type == 4 or self.filter_type == 5 or self.filter_type == 6:
            self.ui.filter_spin.setEnabled(True)
        else:
            self.ui.filter_spin.setEnabled(False)
        self.set_images()

    def bgimage_btn_clicked(self):
        """选择背景图片"""
        file_path, _ = QFileDialog.getOpenFileName(self, "Select Image", "", "Image Files (*.png *.jpg *.jpeg)")
        if file_path:
            self.bg_image = file_path
            self.ui.bg_name.setText(os.path.basename(file_path))
            self.set_images()

    def add_mark_btn_clicked(self):
        """添加水印"""
        self.mark_text = self.ui.mark_line.text()
        self.mark_pos = self.ui.mark_pos.currentText()
        self.set_images()

    def mark_color_btn_clicked(self):
        """选择水印颜色"""
        color = QColorDialog.getColor()
        if color.isValid():
            self.ui.mark_color_btn.setStyleSheet(f"background-color: {color.name()};")
            self.mark_color = color.getRgb()
            self.set_images()

    def merge_images_with_pillow(self, images, canvas_size, positions):
        """
        使用 Pillow 合成图片到一个画布上，并保持高质量。
        :param images: 图片列表（Pillow的Image对象）
        :param canvas_size: 画布大小 (width, height)
        :param positions: 每个图像的放置位置 [(x1, y1), (x2, y2), ...]
        :return: 合成后的 Image 对象
        """
        # 根据颜色创建一个纯色背景的画布
        if self.ui.bgcolor_radio.isChecked():
            canvas = Image.new('RGBA', canvas_size, self.bg_color)  # 使用 RGB 或者 RGBA
        else:
            canvas = Image.new('RGBA', canvas_size, (255, 255, 255, 255))
            # 加载背景图片
            bg_img = Image.open(self.bg_image)
            # 调整背景图片大小以适应画布
            if canvas_size[0] * bg_img.height / bg_img.width >= canvas_size[1]:
                bg_img = bg_img.resize((canvas_size[0], int(canvas_size[0] * bg_img.height / bg_img.width)),
                                       Image.Resampling.LANCZOS)
                canvas.paste(bg_img, (0, int((canvas_size[1] - bg_img.height) / 2)))
            else:
                bg_img = bg_img.resize((int(canvas_size[1] * bg_img.width / bg_img.height), canvas_size[1]),
                                       Image.Resampling.LANCZOS)
                canvas.paste(bg_img, (int((canvas_size[0] - bg_img.width) / 2), 0))
            # 设置背景图片透明度
            canvas = adjust_image_opacity(canvas, (100 - self.ui.bgOpacity_spin.value()) / 100)
            # 设置背景模糊度（px）
            canvas = canvas.filter(ImageFilter.GaussianBlur(int(self.ui.bgDim_spin.value())))
        # 遍历每张图片和对应的位置，粘贴到画布上
        for img, pos in zip(images, positions):
            canvas.paste(img, pos)

        # 滤镜处理
        canvas = add_filter(canvas, self.filter_type, self.ui.filter_spin.value() / 100)
        if canvas.mode != 'RGBA':
            canvas = canvas.convert('RGBA')

        # 添加水印
        if self.mark_text:
            # 创建透明的水印层
            txt = Image.new("RGBA", canvas.size, (0, 0, 0, 0))  # 创建一个透明的图层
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
                position = (canvas.width - max(int(170 + text_width / 2), text_width + 4), 170)
            elif self.mark_pos == "左下":
                position = (max(170 - int(text_width / 2), 4), canvas.height - 170 - text_height)
            elif self.mark_pos == "右下":
                position = (
                    canvas.width - max(int(170 + text_width / 2), text_width + 4), canvas.height - 170 - text_height)
            elif self.mark_pos == "中间":
                position = (int(canvas.width / 2 - text_width / 2), int(canvas.height / 2 - text_height / 2))
            # 添加文字水印
            draw.text(position, self.mark_text, font=font, fill=text_color)

            # 将水印合并到原图
            canvas = Image.alpha_composite(canvas, txt)

        return canvas

    def generate_preview_image(self, image_paths, image_size, main_count, is_left_main):
        """生产预览图片"""
        main_space = self.ui.main_spacing_spin.value()
        minor_space = self.ui.minor_spacing_spin.value()
        outer_space = self.ui.outer_spacing_spin.value()
        center_space = self.ui.center_spacing_spin.value()
        usable_width = image_size[0] - 2 * outer_space - center_space
        usable_height = image_size[1] - 2 * outer_space - main_space * (main_count - 1)
        main_single_height = usable_height / main_count
        minor_single_height = (image_size[1] - 2 * outer_space - minor_space * (main_count * main_count - 1)) / (
                main_count * main_count)
        num = len(image_paths)
        if self.sum_scale == -1:
            self.sum_scale = 0
            self.sum_scale_hw = 0
            self.max_scale = 0
            for i in range(main_count * main_count):
                image = Image.open(image_paths[i % num])
                scale = image.width / image.height
                self.sum_scale_hw += image.height / image.width
                self.sum_scale += scale
                if scale > self.max_scale:
                    self.max_scale = scale
        max_minor_width = self.max_scale * minor_single_height
        if self.sum_scale_ == -1:
            self.sum_scale_ = 0
            self.max_scale_ = 0
            self.sum_scale_hw_ = 0
            for j in range(main_count):
                image = Image.open(image_paths[j % num])
                scale = image.width / image.height
                self.sum_scale_hw_ += image.height / image.width
                self.sum_scale_ += scale
                if scale > self.max_scale_:
                    self.max_scale_ = scale
        images = []
        positions = []
        max_main_width = self.max_scale_ * main_single_height
        if max_minor_width + max_main_width <= usable_width:
            # 将可用高度平均分成main_count份,然后根据图片比例调整宽度
            if is_left_main:
                main_mid_x = (image_size[
                                  0] - center_space - max_minor_width - max_main_width) / 2 + max_main_width / 2
                minor_mid_x = main_mid_x + center_space + (max_minor_width + max_main_width) / 2
            else:
                minor_mid_x = (image_size[
                                   0] - center_space - max_minor_width - max_main_width) / 2 + max_minor_width / 2
                main_mid_x = minor_mid_x + center_space + (max_main_width + max_minor_width) / 2
            for j in range(main_count):
                image = Image.open(image_paths[j % num])
                img = image.resize((int(image.width / image.height * main_single_height), int(main_single_height)),
                                   Image.Resampling.LANCZOS)
                images.append(img)
                positions.append((int(main_mid_x - img.width / 2),
                                  int(outer_space + j * (main_single_height + main_space))))
                for k in range(main_count):
                    image = Image.open(image_paths[(j * main_count + k) % num])
                    img = image.resize(
                        (int(image.width / image.height * minor_single_height), int(minor_single_height)),
                        Image.Resampling.LANCZOS)
                    images.append(img)
                    positions.append((int(minor_mid_x - img.width / 2),
                                      int(outer_space + (j * main_count + k) * (
                                              minor_single_height + minor_space))))
        else:
            # 主图和次图恰好撑满可用宽带，并且主图部分和次图部分高度相同
            ratio = (main_space * (main_count - 1) - usable_width * self.sum_scale_hw - minor_space * (
                    main_count * main_count - 2)) / (minor_space * (
                    main_count * main_count - 1) - usable_width * self.sum_scale_hw_ - main_space * (main_count - 1))
            minor_single_width = usable_width / (ratio + 1)
            main_single_width = minor_single_width * ratio
            if is_left_main:
                main_x = outer_space
                minor_x = main_x + main_single_width + center_space
            else:
                minor_x = outer_space
                main_x = minor_x + minor_single_width + center_space

            current_main_y = (image_size[1] - (
                    main_single_width * self.sum_scale_hw_ + main_count * main_space - main_space)) / 2
            current_minor_y = current_main_y
            for j in range(main_count):
                image = Image.open(image_paths[j % num])
                height = main_single_width * image.height / image.width
                img = image.resize((int(main_single_width), int(height)), Image.Resampling.LANCZOS)
                images.append(img)
                positions.append((int(main_x), int(current_main_y)))
                current_main_y += (height + main_space)
                for k in range(main_count):
                    image = Image.open(image_paths[(j * main_count + k) % num])
                    height = minor_single_width * image.height / image.width
                    img = image.resize((int(minor_single_width), int(height)), Image.Resampling.LANCZOS)
                    images.append(img)
                    positions.append((int(minor_x), int(current_minor_y)))
                    current_minor_y += (height + minor_space)
        return self.merge_images_with_pillow(images, image_size, positions)

    def set_images(self):
        """
        设置图片
        :return:
        """
        if len(self.images_path) == 0:
            return
        image_size = [self.ui.width_spin.value(), self.ui.height_spin.value()]
        start = 0
        to = min(len(self.images_path), self.main_count * self.main_count)
        images = self.generate_preview_image(self.images_path[start:to], image_size, self.main_count, self.is_left_main)

        pil_image = images.convert("RGBA")
        # 将PIL Image 转换为 QPixmap
        qim = ImageQt.ImageQt(pil_image)  # 使用ImageQt模块将PIL Image转为QImage
        pixmap = QPixmap.fromImage(qim)  # 将QImage转换为QPixmap
        width, height = self.ui.show_group.width() - 60, self.ui.show_group.height() - 80
        if pixmap.width() / pixmap.height() > width / height:
            pixmap = pixmap.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)
        else:
            pixmap = pixmap.scaledToHeight(height, Qt.TransformationMode.SmoothTransformation)
        self.ui.show_label.setFixedSize(pixmap.width(), pixmap.height())
        self.ui.show_label.setPixmap(pixmap)


if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = Puzzle()
    window.ui.show()
    sys.exit(app.exec())
