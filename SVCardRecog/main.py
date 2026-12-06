import os
import re
import shutil
from pathlib import Path
import numpy as np
from util.classify.season.classifier67 import classify67
from concurrent.futures import ProcessPoolExecutor, as_completed

import cv2
import imagehash
from PIL import Image, ImageDraw, ImageFont


def find_card(leader,objects,deck_image, threshold=0.75):
    print("正在寻找卡牌...职业: "+leader)
    card_path1 = list(Path("data/card/C").glob("*"))
    card_path2 = list(Path("data/card/"+leader).glob("*"))
    card_path = card_path1 + card_path2
    for card_name in card_path:
        for card_file in card_name.glob("*.png"):
            print(f"正在寻找 {card_file.stem}...")
            pil_image = Image.open(str(card_file)).convert('RGB')
            template_gray = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)

            result = cv2.matchTemplate(deck_image, template_gray, cv2.TM_CCOEFF_NORMED)

            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
            # print(f"卡片: {card_file.stem}, 匹配度: {max_val}")

            if max_val >= threshold:
                top_left = max_loc
                if top_left:
                    print(f"在 {top_left} 处找到卡牌: {card_name.stem} 匹配度: {max_val}")
                    objects.add(card_name.stem)

                    # h, w = template_gray.shape[:2]
                    # bottom_right = (top_left[0] + w, top_left[1] + h)
                    # cv2.rectangle(deck_image, top_left, bottom_right, (0, 255, 0), 2)
                    # pil_image = Image.fromarray(cv2.cvtColor(deck_image, cv2.COLOR_RGB2BGR))
                    # draw = ImageDraw.Draw(pil_image)
                    # font = ImageFont.truetype("simhei.ttf", 12)
                    # text = card_name.stem + "-" + str(max_val)
                    # position = (top_left[0], top_left[1] - 40)
                    # draw.text(position, text, font=font, fill=(0, 255, 0))
                    # deck_image = cv2.cvtColor(np.array(pil_image), cv2.COLOR_BGR2RGB)

    print("卡牌识别结束")

    # cv2.imshow("Detected Card", deck_image)
    # cv2.waitKey(0)
    # cv2.destroyAllWindows()

    if len(objects) > 0:
        for obj in objects:
            print(f"找到卡牌: {obj}")
        return objects
    else:
        return None

def process_deck(deck_file_path):
    objects = set()
    leader = re.search(r"(E|W|R|D|Nmr|Nm|B)(?=page)", deck_file_path.stem).group()
    print(f"正在处理卡组: {deck_file_path.stem}, 职业: {leader}")
    try:
        for deck_file in deck_file_path.glob("*.jpg"):
            print(f"正在处理图片 {deck_file.stem}...")
            deck_image = cv2.imread(str(deck_file))
            find_card(leader,objects, deck_image)
        for deck_file in deck_file_path.glob("*.png"):
            print(f"正在处理图片 {deck_file.stem}...")
            deck_image = cv2.imread(str(deck_file))
            find_card(leader,objects, deck_image)
    except Exception as e:
        print(f"在处理 {deck_file_path.stem} 时发生错误: {e}")
    if len(objects) == 0:
        print(f"未找到卡牌,于卡组: {deck_file_path.stem}")
        deck_name = "无效图片"
    else:
        deck_name = classify67(objects).classify(leader)
    print(f"识别出的卡组: {deck_name}")
    result_path = Path("data/result/"+deck_name+"/")
    if not result_path.exists():
        result_path.mkdir(parents=True)
    shutil.move(str(deck_file_path), str(result_path))
    print(f"已移动 {deck_file_path.stem} 到 {result_path}")

deck_path = Path("data/deck")
deck_files = list(deck_path.rglob("*"))

if __name__ == '__main__':
    with ProcessPoolExecutor(max_workers=30) as executor:
        futures = {executor.submit(process_deck, deck_file_path): deck_file_path for deck_file_path in deck_files}
        for future in as_completed(futures):
            deck_file = futures[future]
            try:
                future.result()
            except Exception as e:
                print(f"在处理 {deck_file.stem} 时发生错误: {e}")
