from django.db import transaction

from baken.engine.protcol import 払戻問合規格, 馬券購入規格
from baken.models import 馬券購入
from baken.models import 馬券購入履歴 
from baken.models import 設定控除率
from race.engine.saigen_yosoku import レース再現設定
from race.models import レース

券種_単勝 = 馬券購入履歴.券種選択肢.単勝
券種_複勝 = 馬券購入履歴.券種選択肢.複勝
券種_枠連 = 馬券購入履歴.券種選択肢.枠連
券種_馬連 = 馬券購入履歴.券種選択肢.馬連
券種_ワイド = 馬券購入履歴.券種選択肢.ワイド
券種_馬単 = 馬券購入履歴.券種選択肢.馬単
券種_3連複 = 馬券購入履歴.券種選択肢.三連複
券種_3連単 = 馬券購入履歴.券種選択肢.三連単


@transaction.atomic
def save_馬券買目(spec: 馬券購入規格) -> 馬券購入履歴:
    """馬券購入規格を受け取り、買い目展開して親(馬券購入履歴)と子(馬券購入)へ保存する"""
    race_obj = レース.objects.get(レースID=spec.レースID)
    買い目_list = spec.原子馬券買目_list()
    点数 = len(買い目_list)
    合計購入額 = 点数 * spec.単価

    履歴_obj = 馬券購入履歴.objects.create(
        購入者_id=spec.購入者_id,
        レース=race_obj,
        券種=spec.券種,
        方式=spec.方式,
        選択内容=spec.選択番号,
        点数=点数,
        単価=spec.単価,
        合計購入額=合計購入額,
    )

    原子馬券_list = [
        馬券購入(
            購入履歴=履歴_obj,
            購入者_id=spec.購入者_id,
            レース=race_obj,
            券種=spec.券種,
            買い目=買い目,
            購入額=spec.単価,
        )
        for 買い目 in 買い目_list
    ]
    馬券購入.objects.bulk_create(原子馬券_list, batch_size=500)

    return 履歴_obj


def 払戻計算(spec: 払戻問合規格) -> list[int]:
    """払戻問合規格を受け取り、原子馬券買目_listの配列順に現在の払戻額（int）を返す"""
    原子買目_list = spec.原子馬券買目_list()
    if not 原子買目_list:
        return []

    race_obj = レース.objects.get(レースID=spec.レースID)
    投票明細_qs = 馬券購入.objects.filter(レース=race_obj, 券種=spec.券種).values_list(
        "買い目", "購入額"
    )

    買い目別購入額_dict: dict[tuple[int, ...], int] = {}
    総票計 = 0
    for 買い目, 購入額 in 投票明細_qs:
        key = tuple(買い目)
        買い目別購入額_dict[key] = 買い目別購入額_dict.get(key, 0) + 購入額
        総票計 += 購入額

    控除率掛け目 = 設定控除率

    # 単一的中券種（単勝・枠連・馬連・馬単・3連複・3連単）
    if spec.券種 not in (券種_複勝, 券種_ワイド):
        結果_list: list[int] = []
        for 買い目 in 原子買目_list:
            的中購入額 = max(買い目別購入額_dict.get(tuple(買い目), 0), 100)
            オッズ = max(1.1, round((総票計 * 控除率掛け目) / 的中購入額, 1))
            結果_list.append(int(round(spec.単価 * オッズ)))
        return 結果_list

    # 複数的中券種（複勝・ワイド）：発走後は確定した的中買い目群から配分、発走前は想定的中数で概算
    if race_obj.状態 == レース.状態選択肢.終了:
        的中総購入額 = sum(買い目別購入額_dict.get(tuple(k), 0) for k in 原子買目_list)
        残余票計 = max(0.0, 総票計 * 控除率掛け目 - 的中総購入額)
        均等配分原資 = 残余票計 / len(原子買目_list)
        結果_list = []
        for 買い目 in 原子買目_list:
            対象購入額 = max(買い目別購入額_dict.get(tuple(買い目), 0), 100)
            オッズ = max(1.1, round(1.0 + (均等配分原資 / 対象購入額), 1))
            結果_list.append(int(round(spec.単価 * オッズ)))
        return 結果_list

    想定的中数 = 2 if (spec.券種 == 券種_複勝 and race_obj.出走数 <= 7) else 3
    結果_list = []
    for 買い目 in 原子買目_list:
        生購入額 = 買い目別購入額_dict.get(tuple(買い目), 0)
        残余票計 = max(0.0, 総票計 * 控除率掛け目 - 生購入額 * 想定的中数)
        均等配分原資 = 残余票計 / 想定的中数
        オッズ = max(1.1, round(1.0 + (均等配分原資 / max(生購入額, 100)), 1))
        結果_list.append(int(round(spec.単価 * オッズ)))
    return 結果_list
