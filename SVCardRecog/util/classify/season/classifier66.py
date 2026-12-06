from ..classifiers import Classifiers
from ..classifier import Classifier

# Elf Rune Royal Dragon Nightmare Avenger Bishop
def elf(set):
    if "圣德芬" in set:
        return "进化妖"
    elif "天枪" in set and "歌迷姐" in set:
        return "进化妖"
    elif "辛西娅" in set:
        return "节奏妖"
    elif "灰岩" in set:
        return "虫妖"
    else:
        return 0

def rune(set):
    if "壮美" in set:
        return "扭蛋法"
    elif "脑控哥" in set or "法小妹" in set:
        return "手法"
    elif "水龙" in set:
        return "增幅法"
    elif "荆棘" in set:
        return "土法"
    else:
        return 0

def royal(set):
    if "八哥" in set:
        return "财宝皇"
    elif "老七" in set or "圣德芬" in set:
        return "奥义皇"
    elif "剑人" in set or "天剑" in set:
        return "爆能皇"
    if "牙签哥" in set:
        return "快皇"
    else:
        return 0

def dragon(set):
    if "小风" in set:
        return "小风龙"
    elif "圣德芬" in set:
        return "奥义龙"
    elif "天刀" in set or "断头" in set:
        return "弃牌龙"
    elif "龙妹" in set:
        return "疾驰龙"
    else:
        return 0

def nightmare(set):
    if "莎木" in set:
        return "抉择梦"
    elif "彼列" in set or "圣德芬" in set:
        return "奥义梦"
    elif "艾瑟拉" in set:
        return "快攻梦"
    elif "恋人" in set:
        return "恋人梦"
    else:
        return 0

def avenger(set):
    if "魔丸" in set:
        return "二妹鱼"
    elif "奥契丝" in set:
        return "人偶鱼"
    elif "圣德芬" in set:
        return "奥义鱼"
    else:
        return 0

def bishop(set):
    if "雾劵花" in set:
        return "骰子教"
    elif "埃忒尔" in set:
        return "守护教"
    if "天书" in set or "康蒂玛":
        return "护符教"
    if "四哥" in set:
        return "纹章教"
    else:
        return 0

def classify66(set):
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

