# coding=utf-8
import json

import numpy as np


class EnhancedJson(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.int64):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        else:
            return super(EnhancedJson, self).default(obj)


def dumps(obj):
    return enhanced_json.encode(obj)


def loads(data):
    return json.loads(data)


def create():
    return json.loads('{}')


def create_array():
    return json.loads('[]')


enhanced_json = EnhancedJson()
