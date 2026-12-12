import json
import re
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from account.views import get_current_torokusha
from baken.models import 馬券購入
from bank.models import 銀行
from race.models import レース, レースTb

券種定義_LIST = [
    {"券種コード": 1, "券種名": "単勝", "選択数": 1, "着順指定": True, "方式選択対象": False, "枠連対象": False},
    {"券種コード": 2, "券種名": "複勝", "選択数": 1, "着順指定": False, "方式選択対象": False, "枠連対象": False},
    {"券種コード": 3, "券種名": "枠連", "選択数": 2, "着順指定": False, "方式選択対象": True, "枠連対象": True},
    {"券種コード": 4, "券種名": "馬連", "選択数": 2, "着順指定": False, "方式選択対象": True, "枠連対象": False},
    {"券種コード": 5, "券種名": "ワイド", "選択数": 2, "着順指定": False, "方式選択対象": True, "枠連対象": False},
    {"券種コード": 6, "券種名": "馬単", "選択数": 2, "着順指定": True, "方式選択対象": True, "枠連対象": False},
    {"券種コード": 7, "券種名": "3連複", "選択数": 3, "着順指定": False, "方式選択対象": True, "枠連対象": False},
    {"券種コード": 8, "券種名": "3連単", "選択数": 3, "着順指定": True, "方式選択対象": True, "枠連対象": False},
]


def _parse_kaime_str(kaime_str: str) -> list[int]:
    """'1 → 2 → 3' や '1 - 2' 形式の買い目文字列を馬番の整数配列へ変換する"""
    return [int(num) for num in re.findall(r"\d+", kaime_str)]


@transaction.atomic
def baken_entry(request, race_id: str):
    """馬券購入画面の表示およびカート確定保存"""
    race_obj = get_object_or_404(レース, レースID=race_id)
    利用者_obj = get_current_torokusha(request)
    口座_obj, _ = 銀行.objects.select_for_update().get_or_create(利用者=利用者_obj)

    if request.method == "POST":
        cart_list = json.loads(request.POST.get("cart_data", "[]"))
        合計購入額_int = sum(int(item["小計"]) for item in cart_list)

        if 合計購入額_int > 口座_obj.保有額:
            messages.error(request, "口座の保有額が不足しています。")
            return redirect("baken:entry", race_id=race_id)

        新規馬券_list: list[馬券購入] = []
        for item in cart_list:
            券種_int = int(item["券種コード"])
            単価_int = int(item["単価"])
            for kaime_str in item["買い目_list"]:
                新規馬券_list.append(
                    馬券購入(
                        購入者=利用者_obj,
                        レース=race_obj,
                        券種=券種_int,
                        買い目=_parse_kaime_str(kaime_str),
                        購入額=単価_int,
                    )
                )

        馬券購入.objects.bulk_create(新規馬券_list)
        口座_obj.保有額 -= 合計購入額_int
        口座_obj.save(update_fields=["保有額"])
        messages.success(request, f"{len(新規馬券_list)}点（合計 {合計購入額_int:,}円）の馬券を購入しました。")
        return redirect("baken:entry", race_id=race_id)

    entries = list(
        レースTb.objects.filter(レース=race_obj)
        .select_related("馬")
        .order_by("馬番")
    )
    horses_json = [
        {"馬番": e.馬番, "枠": e.枠, "馬名": e.馬.馬名}
        for e in entries
    ]

    return render(
        request,
        "baken/entry.html",
        {
            "race": race_obj,
            "entries": entries,
            "bank_obj": 口座_obj,
            "ticket_types": 券種定義_LIST,
            "horses_json": horses_json,
        },
    )


def baken_history(request):
    """現在の利用者の馬券購入・精算履歴一覧"""
    利用者_obj = get_current_torokusha(request)
    tickets = (
        馬券購入.objects.filter(購入者=利用者_obj)
        .select_related("レース")
        .order_by("-id")
    )
    return render(
        request,
        "baken/history.html",
        {
            "user_obj": 利用者_obj,
            "tickets": tickets,
        },
    )


@transaction.atomic
def settle_race_baken(race_id: str) -> None:
    """レース終了後に未確定馬券を的中判定し、払戻額を銀行口座へ加算する（骨格実装）"""
    race_obj = レース.objects.get(レースID=race_id)
    着順確定_list = list(
        レースTb.objects.filter(レース=race_obj).order_by("予想着順", "馬番")
    )
    if not 着順確定_list:
        return

    一着_obj = 着順確定_list[0]
    上位3頭馬番_set = {e.馬番 for e in 着順確定_list[:3]}
    未確定馬券_list = list(
        馬券購入.objects.filter(レース=race_obj, 精算状態=馬券購入.精算状態選択肢.未確定)
    )

    払戻集計_dict: dict[int, int] = {}
    for baken_obj in 未確定馬券_list:
        的中フラグ = False
        配当倍率 = 1.0

        # 単勝（1）・複勝（2）の骨格判定（連勝式の配当計算は後続で拡張）
        if baken_obj.券種 == 1 and baken_obj.買い目 == [一着_obj.馬番]:
            的中フラグ = True
            配当倍率 = float(一着_obj.AIオッズ or 1.0)
        elif baken_obj.券種 == 2 and baken_obj.買い目[0] in 上位3頭馬番_set:
            的中フラグ = True
            該当馬 = next(e for e in 着順確定_list[:3] if e.馬番 == baken_obj.買い目[0])
            配当倍率 = max(1.1, round(float(該当馬.AIオッズ or 1.0) * 0.35, 1))

        if 的中フラグ:
            baken_obj.払戻額 = int(baken_obj.購入額 * 配当倍率)
            baken_obj.精算状態 = 馬券購入.精算状態選択肢.払戻済
            払戻集計_dict[baken_obj.購入者_id] = 払戻集計_dict.get(baken_obj.購入者_id, 0) + baken_obj.払戻額
        else:
            baken_obj.精算状態 = 馬券購入.精算状態選択肢.外れ

    馬券購入.objects.bulk_update(未確定馬券_list, ["払戻額", "精算状態"])

    for torokusha_id, total_payout in 払戻集計_dict.items():
        口座_obj, _ = 銀行.objects.select_for_update().get_or_create(利用者_id=torokusha_id)
        口座_obj.保有額 += total_payout
        口座_obj.save(update_fields=["保有額"])
