import json

# 总活跃量 新活跃用户(上一弹这一弹均有上传)最新弹占比 同一弹上传次数 同一弹上传相同卡组次数 不同弹上传相同卡组次数
def analyze():
    with open('../data/result.json', 'r',encoding='utf-8') as f:
        data = json.load(f)
    OLDusers = {}
    NEWusers = {}
    total_user = 0
    # Continually active users
    active_user = 0
    # User with multiple uploads
    hyperactive_user = 0
    # Same upload count
    same_upload_user = 0
    for key in data["62"]["active_user"]:
        OLDusers[key] = data["62"]["active_user"][key]
    for key in data["63"]["active_user"]:
        NEWusers[key] = data["63"]["active_user"][key]
        total_user += 1
        if OLDusers.get(key) != None:
            active_user += 1
    for key in NEWusers:
        if NEWusers[key]["count"] > 1:
            hyperactive_user += 1
        for key1 in NEWusers[key]["deck"]:
            if NEWusers[key]["deck"][key1] > 1:
                same_upload_user += 1
    print("总用户数量: ", total_user)
    print("连续活跃用户数量: ", active_user)
    print("连续活跃用户占比: ", active_user/total_user)
    print("多次上传用户数量: ", hyperactive_user)
    print("多次上传用户占比: ", hyperactive_user/total_user)
    print("相同上传用户数量: ", same_upload_user)
    print("相同上传用户占比: ", same_upload_user/total_user)

analyze()