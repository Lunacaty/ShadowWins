class Classifiers:
    def __init__(self, set):
        self.classifiers = {}
        self.set = set

    def add_classifier(self, classifier,leader):
        self.classifiers[leader] = classifier

    def classify(self,leader):
        print("正在使用"+leader+"分类器进行分类...")
        flag = self.classifiers[leader].classify(self.set)
        if flag != 0:
            return flag
        return "其他"