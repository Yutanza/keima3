import os
import sys
from pathlib import Path


import random

# Django単体実行用の環境初期化
# BASE_DIR = Path(__file__).resolve().parents[2]
# if str(BASE_DIR) not in sys.path:
#     sys.path.insert(0, str(BASE_DIR))
# os.environ.setdefault("DJANGO_SETTINGS_MODULE", "keima3.settings")

# import django

# django.setup()
# 実際のデータではここに6つの単語リストを流し込みます
# WORD_01 = ["アイ", "アイイ"]
# WORD_02 = ["アアイ", "アアカ"]
# WORD_03 = ["アーヴァイン", "アーヴィッコ"]
# WORD_04 = ["アーヴァ", "アーヴァイン"]
# WORD_05 = ["アアイエバコウイウ", "アーヴュール"]
# WORD_06 = ["サンプル"]  # JS内で参照されている6つ目の配列
from race.syussou_junbi.data_bamei_seisei import (
    WORD_01,WORD_02,WORD_03,WORD_04,WORD_05,WORD_06
)

def generate_horse_name() -> str:
    while True:
        w1 = random.choice(WORD_01)
        w2 = random.choice(WORD_02)
        w3 = random.choice(WORD_03)
        w4 = random.choice(WORD_04)
        w5 = random.choice(WORD_05)
        w6 = random.choice(WORD_06)

        a = w1 + "ノ" if random.randrange(3) < 1 else w1
        o = w2 + "ノ" if random.randrange(3) < 1 else w2

        d = random.randrange(102)
        name = w1
        if d < 101: name = w2
        if d < 100: name = w3
        if d < 98:  name = w4
        if d < 96:  name = w5
        if d < 80:  name = a + w2
        if d < 79:  name = a + w3
        if d < 78:  name = a + w4
        if d < 77:  name = a + w5
        if d < 73:  name = o + w1
        if d < 72:  name = o + w3
        if d < 71:  name = o + w4
        if d < 70:  name = o + w5
        if d < 66:  name = w3 + w1
        if d < 64:  name = w3 + w2
        if d < 62:  name = w3 + w4
        if d < 60:  name = w3 + w5
        if d < 52:  name = w4 + w1
        if d < 50:  name = w4 + w2
        if d < 48:  name = w4 + w3
        if d < 46:  name = w4 + w5
        if d < 38:  name = w5 + w1
        if d < 34:  name = w5 + w2
        if d < 30:  name = w5 + w3
        if d < 26:  name = w5 + w4
        if d < 22:  name = w5 + random.choice(WORD_05)
        if d < 6:   name = w6 + w1
        if d < 4:   name = w6 + w3
        if d < 2:   name = w6 + w5

        if len(name) <= 9:
            return name


def generate_unique_names(count: int = 360) -> list[str]:
    names: set[str] = set()
    while len(names) < count:
        names.add(generate_horse_name())
    return list(names)


# if __name__ == "__main__":
#     bamei_list=generate_unique_names()
#     print(bamei_list[:8])
