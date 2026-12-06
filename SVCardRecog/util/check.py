from pathlib import Path

import matplotlib.pyplot as plt
from PIL import Image

plt.rcParams["font.family"] = ["SimHei"]

deck_path = Path("../data/result/")

for deck_type in deck_path.glob("*"):
    order = 0
    for deck in deck_type.glob("*"):
        order += 1
        if order %10 != 0:
            continue

        count = 0
        for image in deck.glob("*.jpg"):
            count += 1
            if count != 2:
                continue
            img = Image.open(str(image))
            plt.figure(figsize=(8, 6))
            plt.imshow(img)
            plt.axis('off')
            plt.title(
                f"{deck_type.stem} : {deck.stem} : {image.stem}",    # 标题文本
                fontsize=15,           # 字体大小
                color='blue',          # 字体颜色
                pad=20                 # 标题与图片的间距
            )
            plt.show()