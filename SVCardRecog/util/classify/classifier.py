class Classifier:
    def __init__(self,method):
        self.method = method

    def classify(self,set):
        return self.method(set)

