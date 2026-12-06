from ..classifiers import Classifiers
from ..classifier import Classifier

# Elf Rune Royal Dragon Nightmare Avenger Bishop
def elf(set):
    if "蔷薇皇后" in set:
        return "蔷薇妖"
    elif "辛西娅" in set:
        return "节奏妖"
    elif "灰岩" in set:
        return "虫妖"
    else:
        return 0

def rune(set):
    if "唤鬼" in set:
        if "诺曼" in set:
            return "混土增幅法"
        else:
            return "增幅法"
    if "诺诺" in set:
        return "土法"
    else:
        return 0

def royal(set):
    if "蕾忍" in set:
        return "蕾忍皇"
    if "剑圣" in set:
        return "剑圣皇"
    elif "鲁米法师" in set:
        return "中速皇"
    elif "牙签哥" in set:
        return "快攻皇"
    else:
        return 0

def dragon(set):
    if "扎哈尔" in set:
        return "威慑龙"
    if "小风" in set:
        return "小风龙"
    if "夜幕龙" in set:
        return "大哥龙"
    if "宝扇" in set:
        return "快攻龙"
    else:
        return 0

def nightmare(set):
    if "大妖狐" in set:
        return "控制梦"
    if "美杜莎" in set:
        return "中速梦"
    if "木乃伊" in set:
        return "快攻梦"
    else:
        return 0

def avenger(set):
    if "东北鱼姐" in set:
        return "造物鱼"
    elif "奥契斯" in set:
        return "人偶鱼"
    else:
        return 0

def bishop(set):
    if "埃忒尔" in set:
        return "守护教"
    if "教天宫" in set:
        return "潜行教"
    elif "大鸟" in set:
        return "疾驰教"
    elif "杯子" in set:
        return "控制教"
    else:
        return 0


def classify62(set):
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
