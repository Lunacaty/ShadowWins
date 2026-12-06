import json
from pathlib import Path


# 每一弹的活跃人员/数量 活跃人员的上传卡组/数量 活跃次数
# 总活跃量 新活跃用户(上一弹这一弹均有上传)最新弹占比 同一弹上传次数 同一弹上传相同卡组次数 不同弹上传相同卡组次数

def processResult(season):
    result = json.load(open("../data/result.json", "r", encoding="utf-8"))
    result[season] = {
        "active_user": {
            "Hystery": {
                "count": 0,
                "deck": {
                    "土法": 0,
                    "财宝": 1
                }
            }
        },
    }

    deck_path = Path("../data/result/")
    for deck_type in deck_path.glob("*"):
        for deck in deck_type.glob("*"):
            for author in deck.rglob("*.txt"):
                if result[season]["active_user"].get(author.stem) is None:
                    result[season]["active_user"][author.stem] = {
                        "count": 1,
                        "deck": {
                            deck_type.stem: 1
                        }
                    }
                else:
                    result[season]["active_user"][author.stem]["count"] += 1
                    if result[season]["active_user"][author.stem]["deck"].get(deck_type.stem) is None:
                        result[season]["active_user"][author.stem]["deck"][deck_type.stem] = 1
                    else:
                        result[season]["active_user"][author.stem]["deck"][deck_type.stem] += 1
    json.dump(result, open("../data/result.json", "w", encoding="utf-8"), indent=4, ensure_ascii=False)



processResult("63")