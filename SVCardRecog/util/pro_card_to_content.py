import os
from pathlib import Path
import re

from PIL import Image

def crop_card():
    start = [67,162] # x y
    end_x = 467
    leader_path = Path("../data/card")

    print("当前工作目录:", os.getcwd())

    for lead in leader_path.glob("*"):
        for class_path in lead.glob("*"):
            for card_file in class_path.glob("*.png"):
                save_path = Path(f"../data/card/{lead.stem}/{card_file.name}")

                print("卡片目录:" + str(card_file))

                img = Image.open(str(card_file))
                print(f"匹配到卡片：{card_file.stem} 类别：{class_path.stem}")
                resized_img = None
                match class_path.stem:
                    case "amulet":
                        crop_img = img.crop((start[0],start[1],end_x,590))
                        resized_img = crop_img.resize((112, 120))
                    case "minion":
                        crop_img = img.crop((start[0],start[1],end_x,557))
                        resized_img = crop_img.resize((112, 108))
                    case "spell":
                        crop_img = img.crop((start[0],start[1],end_x,612))
                        resized_img = crop_img.resize((112, 127))
                if resized_img is not None:
                    print(f"保存到：{save_path}")
                    resized_img.save(str(save_path))
                    os.remove(str(card_file))
            if not os.listdir(class_path):
                os.rmdir(str(class_path))

def pro_card_to_content():
    leader_path = Path("../data/card")
    target_sizes = [(112,127),(92,105), (97, 110),(108,124),(88,100),(89,102),(86,98),(105,120),
                    (77,87),(74,85),(123,140),(129,146),(103,118),(81,93),(84,97),(116,133)]
    for card_path in leader_path.glob("*"):
        for card_file in card_path.glob("*.png"):
            card_name = re.search(r".+(?=\d*)", str(card_file.stem)).group()
            if card_name:
                print("匹配到卡片："+card_name)
            path = re.search(r"[^0-9]*(?=\d*\..*)",str(card_file)).group()+"/"
            if not Path(path).exists():
                Path(path).mkdir(parents=True, exist_ok=True)
                print("目录不存在,创建卡片目录："+path)
            original_image = Image.open(str(card_file))
            for index,size in enumerate(target_sizes):
                size = (size[0], int(original_image.size[1] * (size[1] / 127)))
                resized_image = original_image.resize(size)
                new_image_path = path + f"{card_file.stem}{index}.png"
                resized_image.save(new_image_path)
                print("复制文件：" + card_file.name + " 到 " + new_image_path + " 大小：" + str(size))
            os.remove(str(card_file))
            print("删除原文件：" + card_file.name)

    print("完成！")

crop_card()
pro_card_to_content()