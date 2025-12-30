import os
import tempfile

import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageFont, ImageDraw
from PySide6.QtCore import QThread, Signal
from moviepy import VideoFileClip, concatenate_audioclips, AudioFileClip

from filters import adjust_image_opacity, add_filter


class MergeThread(QThread):
    merge_finished = Signal(list, int)

    def __init__(self, index, image_paths, image_size, main_count, is_left_main, bg_image, bg_color, filter_type,
                 mark_text,
                 font, mark_color, mark_pos, ui, parent=None):
        super().__init__(parent)
        self.index = index
        self.image_paths = image_paths
        self.image_size = image_size
        self.main_count = main_count
        self.is_left_main = is_left_main
        self.bg_image = bg_image
        self.bg_color = bg_color
        self.filter_type = filter_type
        self.mark_text = mark_text
        self.font = font
        self.mark_color = mark_color
        self.mark_pos = mark_pos
        self.ui = ui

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
            font = ImageFont.truetype(self.font, self.ui.mark_px.value())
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

    def run(self):
        main_space = self.ui.main_spacing_spin.value()
        minor_space = self.ui.minor_spacing_spin.value()
        outer_space = self.ui.outer_spacing_spin.value()
        center_space = self.ui.center_spacing_spin.value()
        usable_width = self.image_size[0] - 2 * outer_space - center_space
        usable_height = self.image_size[1] - 2 * outer_space - main_space * (self.main_count - 1)
        main_single_height = usable_height / self.main_count
        minor_single_height = (self.image_size[1] - 2 * outer_space - minor_space * (
                self.main_count * self.main_count - 1)) / (
                                      self.main_count * self.main_count)
        result_images = []
        num = len(self.image_paths)
        sum_scale = 0
        sum_scale_hw = 0
        max_scale = 0
        for i in range(self.main_count * self.main_count):
            image = Image.open(self.image_paths[i % num])
            scale = image.width / image.height
            sum_scale_hw += image.height / image.width
            sum_scale += scale
            if scale > max_scale:
                max_scale = scale
        max_minor_width = max_scale * minor_single_height
        # 生成main_count张图片
        for i in range(self.main_count):
            sum_scale_ = 0
            max_scale_ = 0
            sum_scale_hw_ = 0
            images = []
            positions = []
            for j in range(self.main_count):
                image = Image.open(self.image_paths[(i * self.main_count + j) % num])
                scale = image.width / image.height
                sum_scale_hw_ += image.height / image.width
                sum_scale_ += scale
                if scale > max_scale_:
                    max_scale_ = scale
            max_main_width = max_scale_ * main_single_height
            if max_minor_width + max_main_width <= usable_width:
                # 将可用高度平均分成main_count份,然后根据图片比例调整宽度
                if self.is_left_main:
                    main_mid_x = (self.image_size[
                                      0] - center_space - max_minor_width - max_main_width) / 2 + max_main_width / 2
                    minor_mid_x = main_mid_x + center_space + (max_minor_width + max_main_width) / 2
                else:
                    minor_mid_x = (self.image_size[
                                       0] - center_space - max_minor_width - max_main_width) / 2 + max_minor_width / 2
                    main_mid_x = minor_mid_x + center_space + (max_main_width + max_minor_width) / 2
                for j in range(self.main_count):
                    image = Image.open(self.image_paths[(i * self.main_count + j) % num])
                    img = image.resize((int(image.width / image.height * main_single_height), int(main_single_height)),
                                       Image.Resampling.LANCZOS)
                    images.append(img)
                    positions.append((int(main_mid_x - img.width / 2),
                                      int(outer_space + j * (main_single_height + main_space))))
                    for k in range(self.main_count):
                        image = Image.open(self.image_paths[(j * self.main_count + k) % num])
                        img = image.resize(
                            (int(image.width / image.height * minor_single_height), int(minor_single_height)),
                            Image.Resampling.LANCZOS)
                        images.append(img)
                        positions.append((int(minor_mid_x - img.width / 2),
                                          int(outer_space + (j * self.main_count + k) * (
                                                  minor_single_height + minor_space))))
            else:
                # 主图和次图恰好撑满可用宽带，并且主图部分和次图部分高度相同
                ratio = (main_space * (self.main_count - 1) - usable_width * sum_scale_hw - minor_space * (
                        self.main_count * self.main_count - 2)) / (minor_space * (
                        self.main_count * self.main_count - 1) - usable_width * sum_scale_hw_ - main_space * (
                                                                           self.main_count - 1))
                minor_single_width = usable_width / (ratio + 1)
                main_single_width = minor_single_width * ratio
                if self.is_left_main:
                    main_x = outer_space
                    minor_x = main_x + main_single_width + center_space
                else:
                    minor_x = outer_space
                    main_x = minor_x + minor_single_width + center_space

                current_main_y = (self.image_size[1] - (
                        main_single_width * sum_scale_hw_ + self.main_count * main_space - main_space)) / 2
                current_minor_y = current_main_y
                for j in range(self.main_count):
                    image = Image.open(self.image_paths[(i * self.main_count + j) % num])
                    height = main_single_width * image.height / image.width
                    img = image.resize((int(main_single_width), int(height)), Image.Resampling.LANCZOS)
                    images.append(img)
                    positions.append((int(main_x), int(current_main_y)))
                    current_main_y += (height + main_space)
                    for k in range(self.main_count):
                        image = Image.open(self.image_paths[(j * self.main_count + k) % num])
                        height = minor_single_width * image.height / image.width
                        img = image.resize((int(minor_single_width), int(height)), Image.Resampling.LANCZOS)
                        images.append(img)
                        positions.append((int(minor_x), int(current_minor_y)))
                        current_minor_y += (height + minor_space)
            result_image = self.merge_images_with_pillow(images, self.image_size, positions)
            result_images.append(result_image)
        self.merge_finished.emit(result_images, self.index)


class BgComposeThread(QThread):
    bg_composed = Signal()

    def __init__(self, bg_img, dir_path, compose_img_list, filter_type, amount, points, img_x, img_y, txt, parent=None):
        super().__init__(parent)
        self.bg_img = bg_img
        self.dir_path = dir_path
        self.compose_img_list = compose_img_list
        self.filter_type = filter_type
        self.amount = amount
        self.points = points
        self.img_x = img_x
        self.img_y = img_y
        self.txt = txt

    def run(self):
        for i in range(len(self.compose_img_list)):
            save_path = self.dir_path + f"/合成_{i + 1}.png"
            img = Image.open(self.compose_img_list[i])
            img = add_filter(img, self.filter_type, self.amount)
            img = np.array(img)
            img = cv2.cvtColor(img, cv2.COLOR_RGBA2BGRA)

            new_points = self.points.astype(np.float32)
            rect = np.array([[0, 0], [img.shape[1], 0], [0, img.shape[0]],
                             [img.shape[1], img.shape[0]]], dtype=np.float32)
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
            warped_image = cv2.warpPerspective(img, final_M, (out_width, out_height), flags=cv2.INTER_CUBIC)
            img = cv2.cvtColor(warped_image, cv2.COLOR_BGRA2RGBA)
            img = Image.fromarray(img)
            bg_img = self.bg_img.copy()
            bg_img.paste(img, (int(self.img_x), int(self.img_y)), img)
            if self.txt:
                bg_img.paste(self.txt, (0, 0), self.txt)
            bg_img.save(save_path)
            self.bg_composed.emit()

class ImageToVideoThread(QThread):
    refresh_sub_bar = Signal(int)
    audio_progress_finished = Signal()

    def __init__(self, image_paths, frame_height, frame_rate, video_width, scroll_speed, output_dir, filter_type, maxtime, audio_paths=None, isLoop=False, text_images=None, show_time=1, parent=None):
        super().__init__(parent)
        self.image_paths = image_paths
        self.frame_height = frame_height
        self.frame_rate = frame_rate
        self.video_width = video_width
        self.scroll_speed = scroll_speed
        self.output_dir = output_dir
        self.filter_type = filter_type
        self.maxtime = maxtime
        self.audio_paths = audio_paths
        self.isLoop = isLoop
        self.text_images = text_images
        self.show_time = show_time
        self.video_path = ''
        self.output_path = ''

    def run(self):
        for i in range(len(self.image_paths)):
            image_path = self.image_paths[i]
            text_image = None
            if len(self.text_images) > 0:
                text_image = self.text_images[i]
            image_name = os.path.basename(image_path)
            only_name = os.path.splitext(image_name)[0]
            output_path = self.output_dir + '/' + only_name + r'.mp4'
            video_path = output_path
            if self.audio_paths is not None and len(self.audio_paths) > 0:
                temp_dir = tempfile.gettempdir()
                video_path = temp_dir + '/scrolling_video.avi'
            self.create_scrolling_video(image_path, video_path, self.frame_height, self.frame_rate, self.video_width, self.scroll_speed, self.filter_type, self.maxtime, text_image, self.show_time)
            if self.audio_paths is not None and len(self.audio_paths) > 0:
                self.add_multiple_audios_to_video(video_path, self.audio_paths, output_path)

    def create_scrolling_video(self, image_path, output_video_path, frame_height=720, frame_rate=30, video_width=1280, scroll_speed=200, fliter_type=0, maxtime=100, text_image=None, show_time=1):
        # 打开图像
        image = Image.open(image_path)
        image = image.resize((video_width, image.height * video_width // image.width))
        amount = 0
        if fliter_type == 6:
            amount = 1.2
        elif fliter_type == 4:
            amount = 1.0
        image = add_filter(image, fliter_type, amount)
        img_width, img_height = image.size

        # 计算图像滚动的总帧数
        total_frames = img_height / scroll_speed  # 视频总时长(秒)
        if maxtime < total_frames:
            total_frames = maxtime
        if show_time > total_frames:
            show_time = total_frames
        show_frames = show_time * frame_rate

        # 视频的编解码器
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        out = cv2.VideoWriter(output_video_path, fourcc, frame_rate, (video_width, frame_height))

        # 每一帧要滚动的像素数
        pixels_per_frame = scroll_speed / frame_rate  # 每帧滚动的像素数

        for frame_idx in range(int(total_frames * frame_rate)):
            # 计算当前帧的起始和结束Y坐标
            y_start = min(int(frame_idx * pixels_per_frame), img_height - frame_height)
            y_end = int(y_start + frame_height)

            if y_end > img_height:
                y_end = img_height

            # 裁剪图像的每一帧
            pil_frame = image.crop((0, y_start, img_width, y_end))
            if text_image is not None and show_frames >= frame_idx:
                pil_frame = Image.alpha_composite(pil_frame.convert('RGBA'), text_image)
            frame = np.array(pil_frame)
            # 转换为BGR格式
            frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)

            # 写入视频文件
            out.write(frame)
            self.refresh_sub_bar.emit(frame_idx)

        out.release()

    def add_multiple_audios_to_video(self, video_path, audio_paths, output_path):
        # 加载视频文件
        video = VideoFileClip(video_path)

        # 加载所有音频文件并循环播放
        audios = [AudioFileClip(path) for path in audio_paths]
        combined_audio = concatenate_audioclips(audios)

        # 如果音频总时长短于视频，循环音频直到视频结束
        if combined_audio.duration < video.duration and self.isLoop:
            loop_count = int(video.duration // combined_audio.duration) + 1
            combined_audio = concatenate_audioclips([combined_audio] * loop_count)
            combined_audio = combined_audio.subclipped(0, video.duration)

        # 如果音频总时长长于视频，裁剪音频到视频时长
        else:
            combined_audio = combined_audio.subclipped(0, video.duration)

        # 设置视频的音频
        video = video.with_audio(combined_audio)

        # 写入输出文件
        video.write_videofile(output_path, codec='libx264', audio_codec='aac', logger=None)
        self.audio_progress_finished.emit()