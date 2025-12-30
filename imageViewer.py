import sys
import cv2
import numpy as np
from PIL import Image
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QImage, QPixmap, QPainter, QPen, QColor
from PySide6.QtWidgets import QApplication, QGraphicsView, QGraphicsScene, QGraphicsPixmapItem, QGraphicsRectItem

from filters import add_filter


class ImageViewer(QGraphicsView):
    def __init__(self, image, width=800, height=800, filter_type=0, amount=0.05, parent=None):
        super().__init__(parent)
        self.new_image = None
        self.setFixedSize(width, height)
        self.image = image
        self.original_image = None
        self.setRenderHint(QPainter.Antialiasing)
        self.setRenderHint(QPainter.SmoothPixmapTransform)
        # 设置取消滑动条
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self.setScene(QGraphicsScene(self))
        self.setSceneRect(0, 0, width, height)
        self.setStyleSheet("QGraphicsView { border: none; background-color: rgba(255, 255, 255, 0); }")

        # 加载图片
        self.adjust_image()
        self.add_filter(filter_type, amount)
        self.pixmap_item = QGraphicsPixmapItem()
        self.scene().addItem(self.pixmap_item)

        # 初始位置
        image_x = (self.width() - self.image.shape[1]) / 2
        image_y = (self.height() - self.image.shape[0]) / 2

        # 初始图片居中
        self.pixmap_item.setX(image_x)
        self.pixmap_item.setY(image_y)
        self.update_image(self.image)

        # 上一次点击位置
        self.last_pos = None
        # 是否移动
        self.is_moving = False

        # 图片的四个角坐标
        self.points = np.array(
            [[image_x, image_y], [image_x + self.image.shape[1], image_y], [image_x, image_y + self.image.shape[0]],
             [image_x + self.image.shape[1], image_y + self.image.shape[0]]],
            dtype=np.float32)
        self.selected_point = None  # 当前选择的角

        # 创建可视化的四个点和边框
        self.rect_items = []
        for point in self.points:
            rect_item = QGraphicsRectItem(QRectF(point[0] - 5, point[1] - 5, 10, 10))
            rect_item.setBrush(QColor(255, 0, 0))
            self.scene().addItem(rect_item)
            self.rect_items.append(rect_item)

    def adjust_image(self):
        """调整图片大小以适应窗口"""
        h, w, _ = self.image.shape
        maxh, maxw = self.sceneRect().height() / 2, self.sceneRect().width() / 2
        if maxw * h >= maxh * w:
            self.image = cv2.resize(self.image, (int(w * maxh / h), int(maxh)), interpolation=cv2.INTER_CUBIC)
        else:
            self.image = cv2.resize(self.image, (int(maxw), int(h * maxw / w)), interpolation=cv2.INTER_CUBIC)
        self.original_image = cv2.cvtColor(self.image, cv2.COLOR_BGR2RGBA)
        self.image = cv2.cvtColor(self.image, cv2.COLOR_BGR2BGRA)  # 转换为BGRA格式
        self.image = self.image.astype(np.uint8)

    def add_filter(self, filter_type, amount):
        pil_image = Image.fromarray(self.original_image)
        pil_image = add_filter(pil_image, filter_type, amount)
        rgb_image = np.array(pil_image)
        # 将RGB转换为BGR
        self.image = cv2.cvtColor(rgb_image, cv2.COLOR_RGBA2BGRA)

    def update_image(self, image):
        """更新图片显示"""
        h, w, n = image.shape
        if n == 4:  # 如果是四通道图像（BGRA）
            image = cv2.cvtColor(image, cv2.COLOR_BGRA2RGBA)  # 转换为 RGBA 格式
        qimg = QImage(image.data, w, h, 4 * w, QImage.Format_RGBA8888)
        pixmap = QPixmap(qimg)
        self.pixmap_item.setPixmap(pixmap)

    def update_size(self, width, height):
        self.setFixedSize(width, height)
        self.setSceneRect(0, 0, width, height)

    def convert_image(self):
        # 计算透视变换
        new_points = self.points.astype(np.float32)
        rect = np.array([[0, 0], [self.image.shape[1], 0], [0, self.image.shape[0]],
                         [self.image.shape[1], self.image.shape[0]]], dtype=np.float32)
        M = cv2.getPerspectiveTransform(rect, new_points)

        min_x = min(new_points[:, 0])
        max_x = max(new_points[:, 0])
        min_y = min(new_points[:, 1])
        max_y = max(new_points[:, 1])

        out_width = int(max_x - min_x)
        out_height = int(max_y - min_y)

        # 计算透视变换的仿射矩阵，平移到正好放入输出图像
        translation_matrix = np.array([[1, 0, -min_x], [0, 1, -min_y], [0, 0, 1]], dtype=np.float32)

        final_M = np.dot(translation_matrix, M)
        final_M = final_M.astype(np.float32)

        # 进行透视变换并获得透明背景的图像
        warped_image = cv2.warpPerspective(self.image, final_M, (out_width, out_height), flags=cv2.INTER_CUBIC)

        self.update_image(warped_image)
        self.pixmap_item.setX(min_x)
        self.pixmap_item.setY(min_y)
        self.new_image = warped_image

    def mousePressEvent(self, event):
        """捕捉按下事件，检查是否点击了角点"""
        for i, rect_item in enumerate(self.rect_items):
            if rect_item.contains(self.mapToScene(event.position().toPoint())):
                self.selected_point = i
                break
        points = self.points.reshape((-1, 1, 2))  # 转换成正确的形状

        # 使用cv2的convexHull来确保点的顺序
        hull = cv2.convexHull(points)
        if cv2.pointPolygonTest(hull, (event.position().x(), event.position().y()), False) > 0:
            self.is_moving = True
            self.last_pos = event.position().toPoint()

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        """处理鼠标拖动，更新角点位置并进行透视变换"""
        if self.selected_point is not None:
            scene_pos = self.mapToScene(event.position().toPoint())

            # 更新角点位置
            self.points[self.selected_point] = np.array([scene_pos.x(), scene_pos.y()])
            self.rect_items[self.selected_point].setRect(scene_pos.x() - 5, scene_pos.y() - 5, 10, 10)

            self.convert_image()
        elif self.is_moving:
            gap_x = event.position().x() - self.last_pos.x()
            gap_y = event.position().y() - self.last_pos.y()
            self.pixmap_item.setX(self.pixmap_item.x() + gap_x)
            self.pixmap_item.setY(self.pixmap_item.y() + gap_y)
            # 更新角点位置
            for i in range(4):
                self.points[i] = np.array([self.points[i][0] + gap_x, self.points[i][1] + gap_y])
                self.rect_items[i].setRect(self.points[i][0] - 5, self.points[i][1] - 5, 10, 10)
            self.last_pos = event.position().toPoint()

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        """释放鼠标后，取消选择角点"""
        self.selected_point = None
        self.is_moving = False
        self.last_pos = None
        super().mouseReleaseEvent(event)
        # 保存新的图像
        # cv2.imwrite(r"D:\Temp\cat\1_.png", self.new_image)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    image_ = cv2.imread(r"D:\Temp\cat\1.jpg", cv2.IMREAD_UNCHANGED)  # 这里替换成你的图片路径
    image_ = cv2.cvtColor(image_, cv2.COLOR_BGR2BGRA)  # 转换为BGRA格式
    viewer = ImageViewer(image_, 800, 800, 2)
    viewer.show()
    sys.exit(app.exec())
