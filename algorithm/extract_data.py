import random

def extract_data(extract_type, data, extract_number):
    if extract_type == 1:  # 最前
        data_list = data[:extract_number]
    elif extract_type == 2:  # 均匀分布
        step = len(data) / extract_number
        data_list = [data[int(i * step)] for i in range(extract_number)]
        if len(data_list) != extract_number:
            data_list = random.sample(data, extract_number)
    elif extract_type == 3:  # 最后
        data_list =  data[-extract_number:]
    elif extract_type == 4: #随机
        data_list = random.sample(data, extract_number)
    else:
        data_list = None
    return data_list


def process_extraction_rules(rules, data):
    extracted_data = []
    for bank in rules:
        bank_id = bank['bankId']
        for extract_rule in bank['extracts']:
            scene_id = extract_rule['sceneId']
            extract_number = extract_rule['extractNumber']
            extract_type = extract_rule['extractType']

            # 筛选对应bankId和sceneId的数据
            scene_data = [item for item in data if item['bankId'] == bank_id and item['sceneId'] == scene_id]

            extracted_scene_data = extract_data(extract_type, scene_data, extract_number)

            extracted_data.extend(extracted_scene_data)
    return extracted_data


# 执行提取操作
# extracted_questions = process_extraction_rules(a_data, b_data)
# print(extracted_questions)
