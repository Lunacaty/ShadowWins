from ..classifiers import Classifiers
from ..classifier import Classifier

# Elf Rune Royal Dragon Nightmare Avenger Bishop
def elf(set):
    if "六爷" in set:
        return "六爷妖"
    elif "辛西娅" in set:
        return "节奏妖"
    elif "灰岩" in set:
        return "虫妖"
    else:
        return 0

def rune(set):
    if "真理团结" in set:
        return "真理法"
    elif "唤鬼" in set:
        if "诺曼" in set:
            return "混土增幅法"
        else:
            return "增幅法"
    elif "诺诺" in set:
        return "土法"
    else:
        return 0

def royal(set):
    if "八哥" in set:
        return "财宝皇"
    elif "鲁米法师" in set:
        if "八姐" in set or "篡夺肯定" in set:
            return "中速财宝皇"
        else:
            return "中速皇"
    else:
        return 0

def dragon(set):
    if "小风" in set:
        if "一哥" in set and "撒旦" in set and "石板" in set:
            return "升天龙"
        else:
            return "小风龙"
    elif "龙妹" in set:
        return "疾驰龙"
    elif "五妹" in set:
        return "侮蔑龙"
    else:
        return 0

def nightmare(set):
    if "莎木" in set:
        return "抉择梦"
    elif "狗妹" in set:
        return "中速梦"
    elif "按摩女将" in set:
        return "快攻梦"
    else:
        return 0

def avenger(set):
    if "阿克西亚" in set:
        return "二妹鱼"
    elif "奥契斯" in set:
        return "人偶鱼"
    elif "创造物充能" in set:
        return "造物鱼"
    else:
        return 0

def bishop(set):
    if "四哥" in set:
        return "纹章教"
    elif "埃忒尔" in set:
        return "守护教"
    elif "狮鹫" in set:
        return "疾驰教"
    else:
        return 0

# def getDecks():
#     decks = []
#     decks.append("六爷妖")
#     decks.append("节奏妖")
#     decks.append("虫妖")
#     decks.append("真理法")
#     decks.append("混土增幅法")
#     decks.append("增幅法")
#     decks.append("土法")
#     decks.append("财宝皇")
#     decks.append("中速财宝皇")
#     decks.append("中速皇")
#     decks.append("升天龙")
#     decks.append("小风龙")
#     decks.append("辱蔑龙")
#     decks.append("疾驰龙")
#     decks.append("抉择梦")
#     decks.append("中速梦")
#     decks.append("快攻梦")
#     decks.append("二妹鱼")
#     decks.append("人偶鱼")
#     decks.append("纹章教")
#     decks.append("守护教")
#     decks.append("其他")
#     decks.append("无效图片")
#     return decks

def classify63(set):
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

# set = set()
# set.add("莎木")
# classifiers = classify63(set)
# print(classifiers.classify())

