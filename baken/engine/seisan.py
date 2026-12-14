import itertools
from django.db import transaction

from baken.models import 馬券購入, 馬券購入履歴
from bank.models import 銀行
from race.models import レース, レースTb
from race.engine.saigen_yosoku import レース再現設定


def get_的中買い目_dict(着順確定_list: list[レースTb]) -> dict[int, list[tuple[int, ...]]]:
    """確定着順リストから全8券種（1〜8）の的中買い目タプル一覧を返す"""
    一着, 二着, 三着 = 着順確定_list[0], 着順確定_list[1], 着順確定_list[2]
    複勝対象数 = 2 if len(着順確定_list) <= 7 else 3
    上位3馬番_list = [一着.馬番, 二着.馬番, 三着.馬番]

    return {
        1: [(一着.馬番,)],
        2: [(e.馬番,) for e in 着順確定_list[:複勝対象数]],
        3: [tuple(sorted((一着.枠, 二着.枠)))],
        4: [tuple(sorted((一着.馬番, 二着.馬番)))],
        5: [tuple(sorted(c)) for c in itertools.combinations(上位3馬番_list, 2)],
        6: [(一着.馬番, 二着.馬番)],
        7: [tuple(sorted(上位3馬番_list))],
        8: [(一着.馬番, 二着.馬番, 三着.馬番)],
    }


def calc_券種確定オッズ(
    買い目別購入額_dict: dict[tuple[int, ...], int],
    的中買い目_list: list[tuple[int, ...]],
    控除率掛け目: float,
) -> dict[tuple[int, ...], float]:
    """券種内の全投票票計から的中買い目ごとの確定オッズを算出する"""
    総票計 = sum(買い目別購入額_dict.values())

    # 単一的中（単勝・枠連・馬連・馬単・3連複・3連単）
    if len(的中買い目_list) == 1:
        買い目_tuple = 的中買い目_list[0]
        的中購入額 = max(買い目別購入額_dict.get(買い目_tuple, 0), 100)
        return {買い目_tuple: max(1.1, round((総票計 * 控除率掛け目) / 的中購入額, 1))}

    # 複数的中（複勝・ワイド）
    的中総購入額 = sum(買い目別購入額_dict.get(k, 0) for k in 的中買い目_list)
    残余票計 = max(0.0, 総票計 * 控除率掛け目 - 的中総購入額)
    均等配分原資 = 残余票計 / len(的中買い目_list)

    return {
        買い目_tuple: max(
            1.1,
            round(1.0 + (均等配分原資 / max(買い目別購入額_dict.get(買い目_tuple, 0), 100)), 1),
        )
        for 買い目_tuple in 的中買い目_list
    }


@transaction.atomic
def 払戻確定(レース_id_str: str) -> None:
    """全8券種の確定オッズを票計集計から算出し、親子テーブルと口座へ払戻精算を行う"""
    race_obj = レース.objects.get(レースID=レース_id_str)
    着順確定_list = list(
        レースTb.objects.filter(レース=race_obj).order_by("予想着順", "馬番")
    )
    if len(着順確定_list) < 3:
        return

    未確定馬券_list = list(
        馬券購入.objects.filter(レース=race_obj, 精算状態=馬券購入.精算状態選択肢.未確定)
    )

    # 1. 券種ごと・買い目ごとの全購入額（プレイヤー＋買支）を集計
    券種別票計_dict: dict[int, dict[tuple[int, ...], int]] = {k: {} for k in range(1, 9)}
    for 馬券_obj in 未確定馬券_list:
        買い目_tuple = tuple(馬券_obj.買い目)
        券種票計_dict = 券種別票計_dict[馬券_obj.券種]
        券種票計_dict[買い目_tuple] = 券種票計_dict.get(買い目_tuple, 0) + 馬券_obj.購入額

    # 2. 全8券種の確定オッズ辞書を構築
    控除率掛け目 = レース再現設定().控除率掛け目
    的中買い目_dict = get_的中買い目_dict(着順確定_list)
    確定オッズ_dict: dict[int, dict[tuple[int, ...], float]] = {
        券種_int: calc_券種確定オッズ(券種別票計_dict[券種_int], 的中買い目_list, 控除率掛け目)
        for 券種_int, 的中買い目_list in 的中買い目_dict.items()
    }

    # 3. 子（馬券購入）の的中判定と払戻計算
    払戻集計_dict: dict[int, int] = {}
    履歴別払戻_dict: dict[int, int] = {}

    for 馬券_obj in 未確定馬券_list:
        確定オッズ = 確定オッズ_dict.get(馬券_obj.券種, {}).get(tuple(馬券_obj.買い目))
        if 確定オッズ is not None:
            馬券_obj.払戻額 = int(馬券_obj.購入額 * 確定オッズ)
            馬券_obj.精算状態 = 馬券購入.精算状態選択肢.払戻済
            払戻集計_dict[馬券_obj.購入者_id] = 払戻集計_dict.get(馬券_obj.購入者_id, 0) + 馬券_obj.払戻額
            if 馬券_obj.購入履歴_id is not None:
                履歴別払戻_dict[馬券_obj.購入履歴_id] = (
                    履歴別払戻_dict.get(馬券_obj.購入履歴_id, 0) + 馬券_obj.払戻額
                )
        else:
            馬券_obj.精算状態 = 馬券購入.精算状態選択肢.外れ

    馬券購入.objects.bulk_update(未確定馬券_list, ["払戻額", "精算状態"], batch_size=500)

    # 4. 親（馬券購入履歴）へ合計払戻額・精算状態を集約反映
    未確定履歴_list = list(
        馬券購入履歴.objects.filter(レース=race_obj, 精算状態=馬券購入履歴.精算状態選択肢.未確定)
    )
    for 履歴_obj in 未確定履歴_list:
        履歴_obj.合計払戻額 = 履歴別払戻_dict.get(履歴_obj.id, 0)
        履歴_obj.精算状態 = (
            馬券購入履歴.精算状態選択肢.払戻済
            if 履歴_obj.合計払戻額 > 0
            else 馬券購入履歴.精算状態選択肢.外れ
        )
    if 未確定履歴_list:
        馬券購入履歴.objects.bulk_update(未確定履歴_list, ["合計払戻額", "精算状態"], batch_size=500)

    # 5. 一般利用者の口座へ払戻金を加算（買支アカウント id=9999 は除外）
    for 登録者_id, 払戻合計 in 払戻集計_dict.items():
        if 登録者_id == 9999:
            continue
        口座_obj, _ = 銀行.objects.select_for_update().get_or_create(利用者_id=登録者_id)
        口座_obj.保有額 += 払戻合計
        口座_obj.save(update_fields=["保有額"])
