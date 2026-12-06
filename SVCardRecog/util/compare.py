from pathlib import Path

my_result_path = Path("E:/Pictures/model/Test/Result/")
program_result_path = Path("../data/result/")

keys = []
my_dict = {}
program_dict = {}

for deck_path in my_result_path.glob("*"):
    for file_path in deck_path.glob("*.jpg"):
        my_dict[file_path.stem] = deck_path.name
        keys.append(file_path.stem)

for deck_path in program_result_path.glob("*"):
    for file_path in deck_path.glob("*.jpg"):
        program_dict[file_path.stem] = deck_path.name

total_count = len(my_dict)
correct_count = 0

for key in keys:
    if key in my_dict and key in program_dict:
        if my_dict[key] == program_dict[key]:
            print(f"{key} is correct")
            correct_count += 1
        else:
            print(f"{key} is incorrect")
    else:
        print(f"{key} is not found in program result")

print(f"Total count: {total_count}")
print(f"Correct count: {correct_count}")
print(f"Accuracy: {correct_count/total_count}")