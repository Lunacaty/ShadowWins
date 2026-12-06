from pathlib import Path

deck_path = Path("../data/result/")
result = {}
total = 0
for deck_type in deck_path.glob("*"):
    for deck in deck_type.glob("*"):
        if result.get(deck_type.stem) is None:
            result[deck_type.stem] = 1
            total += 1
        else:
            result[deck_type.stem] += 1
            total += 1

print(f"Total: {total}")
sorted_items = sorted(result.items(), key=lambda x: x[1], reverse=True)
for item in sorted_items:
    print(f"{item[0]}: {item[1]} - {item[1]/total*100:.2f}%")