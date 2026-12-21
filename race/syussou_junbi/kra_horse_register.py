import os
import random
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

if __name__ == "__main__" and not os.environ.get("DJANGO_SETTINGS_MODULE"):
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "keima3.settings")
    import django

    django.setup()

from account.models import 登録者
from race.models import 馬
from race.syussou_junbi.bamei_seisei import generate_horse_name

# 脚質ごとの基準曲線係数（序盤, 中盤, 終盤）
脚質曲線ベース = [
    (1.18, 1.10, 0.85),  # 0: 逃げ
    (1.06, 1.05, 0.96),  # 1: 先行
    (0.94, 0.98, 1.08),  # 2: 差し
    (0.84, 0.88, 1.18),  # 3: 追込
]


def _gen_skill(mean: float = 0.79, std: float = 0.09) -> float:
    val = random.gauss(mean, std)
    return round(max(0.35, min(0.99, val)), 3)


def _gen_curve() -> tuple[float, float, float]:
    base_early, base_mid, base_late = random.choice(脚質曲線ベース)
    return (
        round(base_early + random.uniform(-0.03, 0.03), 3),
        round(base_mid + random.uniform(-0.03, 0.03), 3),
        round(base_late + random.uniform(-0.03, 0.03), 3),
    )


def _gen_weight(sex: int) -> float:
    base_weight = 455.0 if sex == 馬.性別選択肢.牝 else 480.0
    return base_weight + float(random.randrange(-10, 12, 2))


def KRA馬不足分登録(馬名生成器=generate_horse_name, 目標総数: int = 360) -> list[馬]:
    """馬テーブルが目標総数（360頭）に達するまで不足分のKRA所属馬を一括登録する"""
    既存馬名セット = set(馬.objects.values_list("馬名", flat=True))
    不足数 = max(0, 目標総数 - len(既存馬名セット))
    if 不足数 == 0:
        return []

    kra_owner, _ = 登録者.objects.get_or_create(
        id=0,
        defaults={"username":"kra_official","名前": "KRA公式"},
    )

    新規馬名_list: list[str] = []
    while len(新規馬名_list) < 不足数:
        candidate = 馬名生成器()
        if candidate not in 既存馬名セット:
            既存馬名セット.add(candidate)
            新規馬名_list.append(candidate)

    性別候補 = [
        馬.性別選択肢.牡,
        馬.性別選択肢.牝,
        馬.性別選択肢.セ,
    ]
    開始連番 = 馬.objects.filter(KRA所属区分=馬.所属区分選択肢.KRA所属).count() + 1

    horses: list[馬] = []
    for idx, name in enumerate(新規馬名_list, start=開始連番):
        sex = random.choices(性別候補, weights=[50, 40, 10], k=1)[0]
        early, mid, late = _gen_curve()
        horses.append(
            馬(
                馬_id=f"KRA{idx:04d}",
                馬名=name,
                馬主=kra_owner,
                年齢=random.randint(3, 7),
                馬体重=_gen_weight(sex),
                性別=sex,
                スピード=_gen_skill(),
                持久力=_gen_skill(),
                勝負根性=_gen_skill(),
                KRA所属区分=馬.所属区分選択肢.KRA所属,
                出走前曲線係数_序盤=early,
                出走前曲線係数_中盤=mid,
                出走前曲線係数_終盤=late,
            )
        )

    return 馬.objects.bulk_create(horses)


def 既存馬体重一括更新() -> int:
    """既存馬の基準馬体重を性別に応じて再設定する"""
    horses = list(馬.objects.all())
    for horse in horses:
        horse.馬体重 = _gen_weight(horse.性別)

    馬.objects.bulk_update(horses, ["馬体重"])
    return len(horses)


if __name__ == "__main__":
    created = KRA馬不足分登録()
    print(f"新規 {len(created)} 頭を登録しました（現在合計: {馬.objects.count()} 頭）。")




# import os
# import random
# import sys
# from pathlib import Path

# BASE_DIR = Path(__file__).resolve().parents[2]
# if str(BASE_DIR) not in sys.path:
#     sys.path.insert(0, str(BASE_DIR))

# if __name__ == "__main__" and not os.environ.get("DJANGO_SETTINGS_MODULE"):
#     os.environ.setdefault("DJANGO_SETTINGS_MODULE", "keima3.settings")
#     import django

#     django.setup()

# from race.models import 登録者, 馬

# # 脚質ごとの基準曲線係数（序盤, 中盤, 終盤）
# 脚質曲線ベース = [
#     (1.18, 1.10, 0.85),  # 0: 逃げ
#     (1.06, 1.05, 0.96),  # 1: 先行
#     (0.94, 0.98, 1.08),  # 2: 差し
#     (0.84, 0.88, 1.18),  # 3: 追込
# ]


# def _gen_skill(mean: float = 0.79, std: float = 0.09) -> float:
#     val = random.gauss(mean, std)
#     return round(max(0.35, min(0.99, val)), 3)


# def _gen_curve() -> tuple[float, float, float]:
#     base_early, base_mid, base_late = random.choice(脚質曲線ベース)
#     return (
#         round(base_early + random.uniform(-0.03, 0.03), 3),
#         round(base_mid + random.uniform(-0.03, 0.03), 3),
#         round(base_late + random.uniform(-0.03, 0.03), 3),
#     )


# def KRA馬不足分登録(馬名生成器, 目標総数: int = 360) -> list[馬]:
#     """馬テーブルの総数が目標総数（360頭）に達するまで不足分のKRA所属馬を一括登録する"""
#     既存馬名セット = set(馬.objects.values_list("馬名", flat=True))
#     不足数 = 目標総数 - len(既存馬名セット)

#     kra_owner, _ = 登録者.objects.get_or_create(
#         id=0,
#         defaults={"名前": "KRA公式"},
#     )

#     # 既存の馬名と被らない新規馬名を不足数ぶん確保
#     新規馬名_list: list[str] = []
#     while len(新規馬名_list) < 不足数:
#         candidate = 馬名生成器()
#         if candidate not in 既存馬名セット:
#             既存馬名セット.add(candidate)
#             新規馬名_list.append(candidate)

#     性別候補 = [
#         馬.性別選択肢.牡,
#         馬.性別選択肢.牝,
#         馬.性別選択肢.セ,
#     ]

#     # 既存のKRA連番と衝突しない開始番号を取得
#     開始連番 = 馬.objects.filter(KRA所属区分=馬.所属区分選択肢.KRA所属).count() + 1

#     horses: list[馬] = []
#     for idx, name in enumerate(新規馬名_list, start=開始連番):
#         early, mid, late = _gen_curve()
#         horses.append(
#             馬(
#                 馬_id=f"KRA{idx:04d}",
#                 馬名=name,
#                 馬主=kra_owner,
#                 年齢=random.randint(3, 7),
#                 性別=random.choices(性別候補, weights=[50, 40, 10], k=1)[0],
#                 スピード=_gen_skill(),
#                 持久力=_gen_skill(),
#                 勝負根性=_gen_skill(),
#                 KRA所属区分=馬.所属区分選択肢.KRA所属,
#                 出走前曲線係数_序盤=early,
#                 出走前曲線係数_中盤=mid,
#                 出走前曲線係数_終盤=late,
#             )
#         )

#     return 馬.objects.bulk_create(horses)

# def 既存馬体重一括更新() -> int:
#     horses = list(馬.objects.all())
#     for horse in horses:
#         base_weight = 455.0 if horse.性別 == 馬.性別選択肢.牝 else 480.0
#         horse.馬体重 = base_weight + float(random.randrange(-10, 12, 2))

#     馬.objects.bulk_update(horses, ["馬体重"])
#     return len(horses)


# if __name__ == "__main__":
#     updated_count = 既存馬体重一括更新()
#     print(f"{updated_count} 頭の基準馬体重を更新しました。")

# if __name__ == "__main__":
#     # 1頭分の馬名文字列を返す関数を渡してください
#     from race.syussou_junbi.bamei_seisei import generate_horse_name

#     # created = KRA馬不足分登録(generate_horse_name, 目標総数=360)
#     # print(f"不足分 {len(created)} 頭を新規登録しました（現在合計: {馬.objects.count()} 頭）。")
#     既存馬体重一括更新()
