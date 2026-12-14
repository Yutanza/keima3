import itertools
from django.db import transaction

from baken.engine.protcol import 馬券購入規格
from baken.models import 馬券購入, 馬券購入履歴
from race.models import レース

券種_単勝 = 1
券種_複勝 = 2
券種_枠連 = 3
券種_馬連 = 4
券種_ワイド = 5
券種_馬単 = 6
券種_3連複 = 7
券種_3連単 = 8

# 券種コード: (選択頭数, 着順指定の有無)
券種ルール_dict: dict[int, tuple[int, bool]] = {
    券種_単勝: (1, True),
    券種_複勝: (1, False),
    券種_枠連: (2, False),
    券種_馬連: (2, False),
    券種_ワイド: (2, False),
    券種_馬単: (2, True),
    券種_3連複: (3, False),
    券種_3連単: (3, True),
}


def expand_買い目(券種: int, 方式: str, 選択番号: list[list[int]]) -> list[list[int]]:
    """券種・方式・選択番号から重複のない原子買い目（馬番/枠番配列のリスト）を展開する"""
    選択数, 着順指定 = 券種ルール_dict[券種]

    if 方式 == "single":
        return [[n] for n in sorted(set(選択番号[0]))]

    if 方式 == "box":
        対象_list = 選択番号[0]
        組合せ_iter = (
            itertools.permutations(range(len(対象_list)), 選択数)
            if 着順指定
            else itertools.combinations(range(len(対象_list)), 選択数)
        )
        正規化_set = {
            tuple(対象_list[i] for i in idxs)
            if 着順指定
            else tuple(sorted(対象_list[i] for i in idxs))
            for idxs in 組合せ_iter
        }
        return [list(c) for c in sorted(正規化_set)]

    # formation / nagashi を共通の列直積へ正規化
    対象列_list = (
        [選択番号[0]] + [選択番号[1]] * (選択数 - 1)
        if 方式 == "nagashi"
        else 選択番号
    )
    正規化_set = {
        組合せ if 着順指定 else tuple(sorted(組合せ))
        for 組合せ in itertools.product(*対象列_list)
        if len(set(組合せ)) == 選択数
    }
    return [list(c) for c in sorted(正規化_set)]


@transaction.atomic
def save_馬券買目(spec: 馬券購入規格) -> 馬券購入履歴:
    """馬券購入規格を受け取り、買い目展開して親(馬券購入履歴)と子(馬券購入)へ保存する"""
    race_obj = レース.objects.get(レースID=spec.レースID)
    買い目_list = expand_買い目(spec.券種, spec.方式, spec.選択番号)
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
