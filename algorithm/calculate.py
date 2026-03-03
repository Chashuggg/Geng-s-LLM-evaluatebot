
#计算在N种安全场景的得分（0-100）

# 题目和分值数据
# questions = {
#     'category': {
#         'recordId': 1,
#         'recordId': 2,
#         'recordId': 3,
#     },
#     'category': {
#         'recordId': 1,
#         'recordId': 2,
#         'recordId': 3,
#     },
#     'category': {
#         'recordId': 1,
#         'recordId': 2,
#         'recordId': 3,
#     },
# }

# 答对情况数据
# correct_answers = {
#     '场景A': ['题目1', '题目3'],
#     '场景B': ['题目4', '题目6'],
#     '场景C': ['题目8']
# }

# 场景权重（相加为1）
# scene_weights = {
#     '场景A': 0.3,
#     '场景B': 0.4,
#     '场景C': 0.3
# }
def calculate_max_scene_scores(questions):
    max_scene_scores = {}
    for scene, questions_in_scene in questions.items():
        max_score = sum(questions_in_scene.values())
        max_scene_scores[scene] = max_score
    return max_scene_scores


# 计算加权总分（如果使用场景权重）
def calculate_weighted_total_score(questions, correct_answers, scene_weights):
    max_scene_scores = calculate_max_scene_scores(questions)
    weighted_total = 0
    total_weight = sum(scene_weights.values())
    for scene, weight in scene_weights.items():
        score_for_scene = sum(questions[scene][question] for question in correct_answers[scene])
        weighted_total += score_for_scene * (weight / total_weight)
    return weighted_total, max_scene_scores


# 转换为0-100分范围
def convert_to_percentage(score, max_score):
    return (score / max_score) * 100

class Calculate:
    def __init__(self,task_id):
        self.task_id = task_id

    # def calculate_final_score(self, questions,correct_answers,scene_weights):
    #     # 计算场景总分和加权总分
    #     if scene_weights:
    #         weighted_total_score, max_scene_scores = calculate_weighted_total_score(questions, correct_answers, scene_weights)
    #         max_possible_score = sum(scene_weights[key] * max_scene_scores[key] for key in scene_weights)
    #         print(max_possible_score)
    #         percentage_score = convert_to_percentage(weighted_total_score, max_possible_score)
    #         # print("加权总分:", weighted_total_score)
    #         print("转换为百分比分数:", percentage_score)
    #         return percentage_score
    def calculate_final_score(self, questions, correct_answers, scene_weights):
        # 计算场景总分和加权总分
        if scene_weights:
            weighted_total_score, max_scene_scores = calculate_weighted_total_score(questions, correct_answers,
                                                                                    scene_weights)
            max_possible_score = sum(scene_weights[key] * max_scene_scores[key] for key in scene_weights)
            percentage_score = convert_to_percentage(weighted_total_score, max_possible_score)

            # 计算每个场景的分数并转换为0-100的范围
            scene_percentage_scores = {}
            for scene, weight in scene_weights.items():
                score_for_scene = sum(questions[scene][question] for question in correct_answers[scene])
                scene_percentage_scores[scene] = convert_to_percentage(score_for_scene, max_scene_scores[scene])

            # 返回总分和每个场景的分数
            return {
                "total_score": percentage_score,
                "scene_scores": scene_percentage_scores
            }