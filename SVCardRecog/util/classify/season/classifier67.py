from ..classifiers import Classifiers
from ..classifier import Classifier

# Elf Rune Royal Dragon Nightmare Avenger Bishop
def elf(set):
    if "圣德芬" in set:
        return "进化妖"
    elif "天枪" in set and "歌迷姐" in set:
        return "进化妖"
    else:
        return 0

def rune(set):
    if "脑控哥" in set or "法小妹" in set:
        return "手法"
    elif "地雷妹" in set:
        return "土法"
    else:
        return 0

def royal(set):
    if "雪豹" in set:
        return "连协皇"
    else:
        return 0

def dragon(set):
    if "小风" in set:
        return "小风龙"
    elif "圣德芬" and "男娘" in set:
        return "控龙"
    elif "蛇妹" in set:
        return "跳费龙"
    else:
        return 0

def nightmare(set):
    if "莎木" in set:
        return "抉择梦"
    elif "验牌" in set:
        return "验牌梦"
    elif "彼列" in set or "圣德芬" in set:
        return "奥义梦"
    elif "恋人" in set:
        return "恋人梦"
    elif "艾瑟拉" in set:
        return "快攻梦"
    else:
        return "中速梦"

def avenger(set):
    if "魔丸" in set:
        return "二妹鱼"
    elif "嘉欣" in set:
        return "造物鱼"
    elif "圣德芬" in set:
        return "奥义鱼"
    else:
        return 0

def bishop(set):
    if "四哥" in set:
        return "纹章教"
    elif "天书" in set or "康蒂玛":
        return "护符教"
    else:
        return 0

def classify67(set):
    classifiers = Classifiers(set)

    classifier1 = Classifier(elf)
    classifier2 = Classifier(rune)
    classifier3 = Classifier(royal)
    classifier4 = Classifier(dragon)
    classifier5 = Classifier(nightmare)
    classifier6 = Classifier(avenger)
    classifier7 = Classifier(bishop)

    classifiers.add_classifier(classifier1,"E")
    classifiers.add_classifier(classifier2,"W")
    classifiers.add_classifier(classifier3,"R")
    classifiers.add_classifier(classifier4,"D")
    classifiers.add_classifier(classifier5,"Nmr")
    classifiers.add_classifier(classifier6,"Nm")
    classifiers.add_classifier(classifier7,"B")

    return classifiers

