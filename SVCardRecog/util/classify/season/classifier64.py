from ..classifiers import Classifiers
from ..classifier import Classifier

# Elf Rune Royal Dragon Nightmare Avenger Bishop
def elf(set):
    if "六爷" in set:
        return "六爷妖"
    elif "蔷薇" in set:
        return "蔷薇妖"
    elif "辛西娅" in set:
        return "节奏妖"
    elif "灰岩" in set:
        return "虫妖"
    else:
        return 0

def rune(set):
    if "瓦姆" in set:
        return "随从法"
    elif "唤鬼" in set:
        if "诺曼" in set:
            return "混土增幅法"
        else:
            return "增幅法"
    elif "荆棘" in set:
        return "土法"
    else:
        return 0

def royal(set):
    if "八哥" in set:
        return "财宝皇"
    elif "鲁米法师" in set:
        if "老七" in set:
            return "奥义皇"
        else:
            return "中速皇"
    if "红蓝" in set:
        return "脸皇"
    if "剑圣" in set:
        return "剑圣皇"
    else:
        return 0

def dragon(set):
    if "小风" in set:
        if "一哥" in set and "撒旦" in set:
            return "升天龙"
        else:
            return "小风龙"
    elif "龙妹" in set:
        return "疾驰龙"
    else:
        return 0

def nightmare(set):
    if "莎木" in set:
        return "抉择梦"
    elif "彼列" in set:
        return "奥义梦"
    elif "艾瑟拉" in set:
        return "快攻梦"
    elif "双绝" in set:
        return "中速梦"
    else:
        return 0

def avenger(set):
    if "魔丸" in set:
        return "二妹鱼"
    elif "奥契丝" in set:
        return "人偶鱼"
    elif "鱼天宫" in set:
        return "造物鱼"
    else:
        return 0

def bishop(set):
    if "四哥" in set:
        return "纹章教"
    elif "埃忒尔" in set:
        return "守护教"
    else:
        return 0

def classify64(set):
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

