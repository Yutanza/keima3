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

from race.models import 登録者, レース, レースTb, 馬
from race.engine.race_run import レース実行保存
from race.engine.race_run import レース事前予測保存, レース実行保存
from baken.engine.kaisasae import 買支実行


def _calc_枠番_list(n: int) -> list[int]:
    """出走頭数に応じたJRA準拠の枠番リスト（1〜8枠）を返す"""
    if n <= 8:
        return list(range(1, n + 1))

    counts = [1] * 8
    extra = n - 8
    while extra > 0:
        for i in range(7, -1, -1):
            if extra <= 0:
                break
            counts[i] += 1
            extra -= 1

    枠番_list: list[int] = []
    for 枠番, cnt in enumerate(counts, start=1):
        枠番_list.extend([枠番] * cnt)
    return 枠番_list


def レース出走作成(
    レースID: str,
    距離: int,
    レース種別: int = レース.レース種別選択肢.芝,
    天気: int = レース.天気選択肢.晴,
    馬場: int = レース.馬場選択肢.良,
    レース名: str = "",
    周回方向: int = レース.周回方向選択肢.右,
    コーナー数: int | None = None,
    出走数: int = 16,
) -> レース:
    """レース条件と出走明細をDBへ保存し、予測実行できる状態に整える"""
    kra_owner, _ = 登録者.objects.get_or_create(
        id=0,
        defaults={"名前": "KRA公式"},
    )

    if コーナー数 is None:
        if 周回方向 == レース.周回方向選択肢.直線:
            コーナー数 = 0
        else:
            コーナー数 = 2 if 距離 < 1600 else 4

    race = レース.objects.create(
        レースID=レースID,
        レース名=レース名 or f"KRA特別_{レースID[-3:]}",
        レース種別=レース種別,
        距離=距離,
        馬場=馬場,
        天気=天気,
        周回方向=周回方向,
        コーナー数=コーナー数,
        出走数=出走数,
        開催者=kra_owner,
        状態=レース.状態選択肢.確定,
    )

    # 360頭のKRA所属馬から出走頭数分をランダム抽出
    所属全頭 = list(馬.objects.filter(KRA所属区分=馬.所属区分選択肢.KRA所属))
    抽出所属馬_list = random.sample(所属全頭, 出走数)

    枠番_list = _calc_枠番_list(出走数)
    馬体重_list=[h.馬体重 for h in 抽出所属馬_list]

    馬体重差_list=[w-(sum(馬体重_list)/len(馬体重_list)) for w in 馬体重_list]

    斤量_list = [
        54.0 if h.性別 == 馬.性別選択肢.牝 else 56.0
        for h in 抽出所属馬_list
    ]
    斤量平均 = sum(斤量_list) / 出走数

    出走_list: list[レースTb] = []
    for idx, horse in enumerate(抽出所属馬_list):
        馬番 = idx + 1
        出走_list.append(
            レースTb(
                レース=race,
                馬=horse,
                枠=枠番_list[idx],
                馬番=馬番,
                馬体重=馬体重_list[idx],
                馬体重差=round(馬体重差_list[idx],2),
                斤量=斤量_list[idx],
                斤量差=round(斤量_list[idx] - 斤量平均, 2),
            )
        )

    # レースTb.objects.bulk_create(出走_list)
    # return race
    
    #レース実行保存を呼び出す
    レースTb.objects.bulk_create(出走_list)
    レース事前予測保存(race.レースID)
    買支実行(race.レースID)
    race.refresh_from_db()
    return race



if __name__ == "__main__":
    # 001〜003は作成済みのため、004以降で新規レースを生成して予測実行へ流す
    sample_races = [
        {
            "レースID": "2026120701004",
            "レース名": "師走ステークス",
            "レース種別": レース.レース種別選択肢.芝,
            "距離": 2000,
            "天気": レース.天気選択肢.晴,
            "馬場": レース.馬場選択肢.良,
            "コーナー数": 4,
            "出走数": 16,
        },
        {
            "レースID": "2026120701005",
            "レース名": "寒椿ダート特別",
            "レース種別": レース.レース種別選択肢.ダート,
            "距離": 1400,
            "天気": レース.天気選択肢.曇,
            "馬場": レース.馬場選択肢.稍重,
            "コーナー数": 2,
            "出走数": 14,
        },
    ]

    for params in sample_races:
        作成レース = レース出走作成(**params)
        レース実行保存(作成レース.レースID)
        print(f"{作成レース.レースID}（{作成レース.レース名}）の生成と予測保存が完了しました。")

        
