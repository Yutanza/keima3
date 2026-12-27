from django.db import transaction

from account.models import 登録者
from baken.engine.kaime import (
    save_馬券買目,
    券種_単勝,
    券種_複勝,
    券種_枠連,
    券種_馬連,
    券種_ワイド,
    券種_馬単,
    券種_3連複,
    券種_3連単,
)
from baken.engine.protcol import 馬券購入規格
from race.models import レース, レースTb

# from bank

買支予算設定_dict: dict[int, int] = {
    券種_単勝: 14000,
    券種_複勝: 14000,
    券種_枠連: 12000,
    券種_馬連: 12000,
    券種_ワイド: 12000,
    券種_馬単: 12000,
    券種_3連複: 12000,
    券種_3連単: 12000,
}


def get_買支登録者() -> 登録者:
    """システム用の買支アカウントを取得・生成する"""
    obj, _ = 登録者.objects.get_or_create(id=9999, defaults={"username": "ai_market_maker","名前": "AIマーケットメイカー"})
    return obj


@transaction.atomic
def 買支実行(レース_id_str: str) -> None:
    """指定レースの全券種買支馬券（全1円ボックス＋個別予算）を 馬券購入規格 経由で一括登録する"""
    race_obj = レース.objects.get(レースID=レース_id_str)
    出走_list = list(レースTb.objects.filter(レース=race_obj).order_by("馬番"))
    買支登録者 = get_買支登録者()

    # 1. 全券種・全買い目を1円ずつベース購入（個別設定額とは別枠）
    全馬番_list = [e.馬番 for e in 出走_list]
    全枠番_list = [e.枠 for e in 出走_list]  # 重複を残し、2頭以上枠のゾロ目を含める
    for 券種 in 買支予算設定_dict:
        save_馬券買目(
            馬券購入規格(
                購入者=買支登録者,
                レースID=レース_id_str,
                券種=券種,
                方式="box",
                選択番号=[全枠番_list if 券種 == 券種_枠連 else 全馬番_list],
                単価=1,
            )
        )

    # 2. 単勝・複勝用：各馬のAIオッズ逆数から支持率を正規化
    仮支持率_list = [1.0 / float(e.AIオッズ) for e in 出走_list]
    支持率合計 = sum(仮支持率_list)
    支持率_list = [w / 支持率合計 for w in 仮支持率_list]

    上位_list = sorted(出走_list, key=lambda e: float(e.AIオッズ or 999.9))[:5]
    上位馬番_list = [e.馬番 for e in 上位_list]
    上位枠番_list = [e.枠 for e in 上位_list]

    # 3. 券種別の個別設定額による購入
    for 券種, 購入総額 in 買支予算設定_dict.items():
        if 券種 in (券種_単勝, 券種_複勝):
            for e, 支持率 in zip(出走_list, 支持率_list):
                save_馬券買目(
                    馬券購入規格(
                        購入者=買支登録者,
                        レースID=レース_id_str,
                        券種=券種,
                        方式="single",
                        選択番号=[[e.馬番]],
                        単価=int(購入総額 * 支持率),  # 1円未満切り捨て
                    )
                )
            # continue
        else:
            選択番号 = [上位枠番_list] if 券種 == 券種_枠連 else [上位馬番_list]
            規格 = 馬券購入規格(
                購入者=買支登録者,
                レースID=レース_id_str,
                券種=券種,
                方式="box",
                選択番号=選択番号,
                単価=100,
            )
            点数 = len(規格.原子馬券買目_list())
            規格.単価 = (購入総額 // 点数 // 100) * 100
            save_馬券買目(規格)
