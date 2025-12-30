from PIL import Image, ImageEnhance, ImageFilter
import numpy as np


def add_filter(img, filter_type, amount=0.05):
    if filter_type == 0:
        pass
    elif filter_type == 1:  # 黑白
        img = apply_black_and_white_filter(img)
    elif filter_type == 2:  # 复古
        img = apply_vintage_filter(img)
    elif filter_type == 3:  # 锐化
        img = apply_sharpen_filter(img)
    elif filter_type == 4:  # 模糊
        img = apply_blur_filter(img, amount)
    elif filter_type == 5:  # 饱和度
        img = apply_saturation_filter(img, amount)
    elif filter_type == 6:  # 对比度
        img = apply_contrast_filter(img, amount)
    elif filter_type == 7:  # 暖色调
        img = apply_warm_filter(img)
    elif filter_type == 8:  # 冷色调
        img = apply_cool_filter(img)
    elif filter_type == 9:  # 高亮
        img = apply_highlight_filter(img)
    elif filter_type == 10:  # 柔和
        img = apply_soft_filter(img)
    elif filter_type == 11:  # 明亮
        img = apply_bright_filter(img)
    elif filter_type == 12:  # 怀旧
        img = apply_old_filter(img)
    return img


def add_noise(img, amount=0.05):
    """给图像添加噪声"""
    img_array = np.array(img)
    noise = np.random.normal(0, 255 * amount, img_array.shape).astype(np.uint8)
    noisy_img = np.clip(img_array + noise, 0, 255)
    return Image.fromarray(noisy_img)


def apply_black_and_white_filter(img):
    """应用黑白滤镜"""
    return img.convert("L")


def apply_vintage_filter(img):
    """应用复古滤镜"""
    # 转换为 RGB
    img = img.convert("RGB")
    img_array = np.array(img)

    # 调整色调为暖色调（泛黄）
    r, g, b = img_array[:, :, 0], img_array[:, :, 1], img_array[:, :, 2]

    # 调整红色、绿色、蓝色通道，模拟复古的黄色调
    img_array[:, :, 0] = np.clip(r * 1.2, 0, 255)  # 红色加强
    img_array[:, :, 1] = np.clip(g * 1.0, 0, 255)  # 绿色保持
    img_array[:, :, 2] = np.clip(b * 0.8, 0, 255)  # 蓝色减弱

    # 转换回 PIL 图像
    img = Image.fromarray(img_array.astype('uint8'))

    # 增加复古感的色彩
    enhancer = ImageEnhance.Color(img)
    img = enhancer.enhance(0.9)  # 降低饱和度，使图片更褪色

    enhancer = ImageEnhance.Contrast(img)
    img = enhancer.enhance(0.9)  # 增强对比度

    return img


def apply_sharpen_filter(img):
    """应用锐化滤镜"""
    sharpened_img = ImageEnhance.Sharpness(img).enhance(3.0)
    return sharpened_img


def apply_blur_filter(img, amount):
    """应用模糊滤镜"""
    blurred_img = img.filter(ImageFilter.GaussianBlur(amount * 1.5))
    return blurred_img


def apply_saturation_filter(img, amount):
    """应用饱和度滤镜"""
    return ImageEnhance.Color(img).enhance(amount)


def apply_contrast_filter(img, amount):
    """应用对比度滤镜"""
    return ImageEnhance.Contrast(img).enhance(amount)


def apply_warm_filter(img):
    """应用暖色调滤镜"""
    img_array = np.array(img)
    img_array[:, :, 0] = np.clip(img_array[:, :, 0] * 1.2, 0, 255)
    img_array[:, :, 1] = np.clip(img_array[:, :, 1] * 1.1, 0, 255)
    img_array[:, :, 2] = np.clip(img_array[:, :, 2] * 1.0, 0, 255)
    return Image.fromarray(img_array.astype('uint8'))


def apply_cool_filter(img):
    """应用冷色调滤镜"""
    img_array = np.array(img)
    img_array[:, :, 0] = np.clip(img_array[:, :, 0] * 0.9, 0, 255)
    img_array[:, :, 1] = np.clip(img_array[:, :, 1] * 1.0, 0, 255)
    img_array[:, :, 2] = np.clip(img_array[:, :, 2] * 1.2, 0, 255)
    return Image.fromarray(img_array.astype('uint8'))


def apply_highlight_filter(img):
    """应用高亮滤镜"""
    return ImageEnhance.Brightness(img).enhance(1.2)


def apply_soft_filter(img):
    """应用柔化滤镜"""
    return ImageEnhance.Brightness(img).enhance(0.98)


def apply_bright_filter(img):
    """应用明亮滤镜"""
    return ImageEnhance.Brightness(img).enhance(1.15)


def apply_old_filter(img):
    """应用怀旧滤镜"""
    # 转换为 RGB
    img = img.convert("RGB")
    img_array = np.array(img)

    # 调整色调为暖色调（泛黄）
    r, g, b = img_array[:, :, 0], img_array[:, :, 1], img_array[:, :, 2]

    # 调整红色、绿色、蓝色通道，模拟复古的黄色调
    img_array[:, :, 0] = np.clip(r * 1.1, 0, 255)  # 红色加强
    img_array[:, :, 1] = np.clip(g * 1.0, 0, 255)  # 绿色保持
    img_array[:, :, 2] = np.clip(b * 0.9, 0, 255)  # 蓝色减弱

    # 转换回 PIL 图像
    img = Image.fromarray(img_array.astype('uint8'))

    # 增加复古感的色彩
    enhancer = ImageEnhance.Color(img)
    img = enhancer.enhance(0.9)  # 降低饱和度，使图片更褪色

    enhancer = ImageEnhance.Contrast(img)
    img = enhancer.enhance(0.9)  # 增强对比度

    return img


def adjust_image_opacity(img, opacity):
    """
    调整图片的透明度
    :param img: 图片
    :param opacity: 透明度值，范围 [0, 1]，0 是完全透明，1 是完全不透明
    :return: 调整后的图片
    """
    # 确保图片有透明通道（RGBA）
    img = img.convert("RGBA")

    img = img.convert("RGBA")
    data = np.array(img)

    # 调整Alpha通道（第4通道）
    data[..., 3] = data[..., 3] * opacity  # 修改Alpha通道

    # 将数据转回图像
    return Image.fromarray(data)


if __name__ == '__main__':
    img_ = Image.open(r"D:\Temp\cat\1.jpg")
    img_ = adjust_image_opacity(img_, 0.1)
    img_.show()
