# import os
import random
# import sys
# from pathlib import Path

# BASE_DIR = Path(__file__).resolve().parents[2]
# if str(BASE_DIR) not in sys.path:
#     sys.path.insert(0, str(BASE_DIR))

# if __name__ == "__main__" and not os.environ.get("DJANGO_SETTINGS_MODULE"):
#     os.environ.setdefault("DJANGO_SETTINGS_MODULE", "keima3.settings")
#     import django

#     django.setup()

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


def 馬生成(馬主: 登録者, 目標登録数: int) -> list[馬]:
    """指定された馬主の所有馬が目標登録数に達するまで不足分を一括生成・登録する"""
    現登録数 = 馬.objects.filter(馬主=馬主).count()
    不足数 = 目標登録数 - 現登録数
    if 不足数 <= 0:
        return []

    既存馬名_set = set(馬.objects.values_list("馬名", flat=True))
    新規馬名_list: list[str] = []
    while len(新規馬名_list) < 不足数:
        candidate = generate_horse_name()
        if candidate not in 既存馬名_set:
            既存馬名_set.add(candidate)
            新規馬名_list.append(candidate)

    性別候補_list = [
        馬.性別選択肢.牡,
        馬.性別選択肢.牝,
        馬.性別選択肢.セ,
    ]

    KRA公式判定 = 馬主.id == 0
    所属区分 = 馬.所属区分選択肢.KRA所属 if KRA公式判定 else 馬.所属区分選択肢.一般
    馬id接頭辞 = "KRA" if KRA公式判定 else f"U{馬主.id:04d}_"
    開始連番 = 現登録数 + 1

    登録馬_list: list[馬] = []
    for idx, name in enumerate(新規馬名_list, start=開始連番):
        sex = random.choices(性別候補_list, weights=[50, 40, 10], k=1)[0]
        early, mid, late = _gen_curve()
        登録馬_list.append(
            馬(
                馬_id=f"{馬id接頭辞}{idx:04d}",
                馬名=name,
                馬主=馬主,
                年齢=random.randint(3, 7),
                馬体重=_gen_weight(sex),
                性別=sex,
                スピード=_gen_skill(),
                持久力=_gen_skill(),
                勝負根性=_gen_skill(),
                KRA所属区分=所属区分,
                出走前曲線係数_序盤=early,
                出走前曲線係数_中盤=mid,
                出走前曲線係数_終盤=late,
            )
        )

    return 馬.objects.bulk_create(登録馬_list)


def KRA馬不足分登録(目標総数: int = 360) -> list[馬]:
    """KRA公式の所有馬が目標総数（360頭）に達するまで不足分を一括登録する"""
    kra_owner, _ = 登録者.objects.get_or_create(
        id=0,
        defaults={"username": "kra_official", "名前": "KRA公式"},
    )
    return 馬生成(kra_owner, 目標総数)


def 既存馬体重一括更新() -> int:
    """既存馬の基準馬体重を性別に応じて再設定する"""
    horses = list(馬.objects.all())
    for horse in horses:
        horse.馬体重 = _gen_weight(horse.性別)

    馬.objects.bulk_update(horses, ["馬体重"])
    return len(horses)


# if __name__ == "__main__":
#     created = KRA馬不足分登録()
#     print(f"新規 {len(created)} 頭を登録しました（現在合計: {馬.objects.count()} 頭）。")
