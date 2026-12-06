from pathlib import Path
import shutil

deck_path = Path("../data/result/")
prior_path = Path("../data/deck/")
for deck_class in deck_path.glob("*"):
    for deck_bolder in deck_class.glob("*"):
        shutil.move(str(deck_bolder),str(prior_path))