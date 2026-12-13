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
        if race_obj.状態 not in (レース.状態選択肢.投票受付中, レース.状態選択肢.確定):
            messages.error(request, "このレースはすでに馬券の発売を締め切っています。")
            return redirect("baken:entry", race_id=race_id)
        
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


