from django.db import transaction

from account.models import 登録者
from baken.engine.kaime import (
    expand_買い目,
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
    obj, _ = 登録者.objects.get_or_create(id=9999, defaults={"名前": "AIマーケットメイカー"})
    return obj


@transaction.atomic
def 買支実行(レース_id_str: str) -> None:
    """指定レースの全8券種買支馬券を 馬券購入規格 経由で一括登録する"""
    race_obj = レース.objects.get(レースID=レース_id_str)
    出走_list = list(レースTb.objects.filter(レース=race_obj).order_by("馬番"))
    買支登録者 = get_買支登録者()

    上位_list = sorted(出走_list, key=lambda e: float(e.AIオッズ or 999.9))[:5]
    上位馬番_list = [e.馬番 for e in 上位_list]
    上位枠番_list = [e.枠 for e in 上位_list]

    for 券種, 購入総額 in 買支予算設定_dict.items():
        方式 = "single" if 券種 in (券種_単勝, 券種_複勝) else "box"
        選択番号 = [上位枠番_list] if 券種 == 券種_枠連 else [上位馬番_list]

        点数 = len(expand_買い目(券種, 方式, 選択番号))
        単価 = (購入総額 // 点数 // 100) * 100

        save_馬券買目(
            馬券購入規格(
                購入者_id=買支登録者.id,
                レースID=レース_id_str,
                券種=券種,
                方式=方式,
                選択番号=選択番号,
                単価=単価,
            )
        )
