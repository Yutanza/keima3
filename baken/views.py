import json
from django.contrib import messages 
from django.db import transaction 
from django.shortcuts import get_object_or_404, redirect, render

from account.views import get_現登録者
from django.contrib.auth.decorators import login_required

from baken.engine.kaime import save_馬券買目
from baken.engine.protcol import 馬券購入規格
from baken.models import 馬券購入履歴
from bank.models import 銀行
from race.models import レース, レースTb

from django.http import JsonResponse
from django.views.decorators.http import require_POST
from baken.engine.kaime import save_馬券買目, 払戻計算,券種_単勝
from baken.engine.protcol import 払戻問合規格, 馬券購入規格
from bank.trade import error_残高不足, 引落操作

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

@login_required
@transaction.atomic
def 馬券出走表(request, race_id: str):
    """馬券購入画面の表示およびカート確定保存"""
    race_obj = get_object_or_404(レース, レースID=race_id)
    利用者_obj = get_現登録者(request)
    口座_obj, _ = 銀行.objects.select_for_update().get_or_create(利用者=利用者_obj)

    if request.method == "POST":
        if race_obj.状態 not in (レース.状態選択肢.投票受付中, レース.状態選択肢.確定):
            messages.error(request, "このレースはすでに馬券の発売を締め切っています。")
            return redirect("baken:entry", race_id=race_id)

        cart_list = json.loads(request.POST.get("cart_data", "[]"))
        規格_list :list[馬券購入規格] = []
        総点数_int = 0
        合計購入額_int = 0

        for item in cart_list:
            規格=馬券購入規格(
                購入者=利用者_obj,
                レースID=race_id,
                券種=int(item["券種コード"]),
                方式=str(item["方式コード"]),
                選択番号=[[int(n) for n in col] for col in item["選択番号"]],
                単価=int(item["単価"]),
            )
            点数 = len(規格.原子馬券買目_list())
            規格_list.append(規格)
            総点数_int += 点数
            合計購入額_int += 点数 * 規格.単価

        try:
            引落操作(合計購入額_int, 利用者_obj)
        except error_残高不足 as e:
            messages.error(request, str(e))
            return redirect("baken:entry", race_id=race_id)

        for 規格 in 規格_list:
            save_馬券買目(規格)
        messages.success(request, f"{総点数_int}点（合計 {合計購入額_int:,}円）の馬券を購入しました。")
        return redirect("baken:entry", race_id=race_id)

    entries = list(
        レースTb.objects.filter(レース=race_obj)
        .select_related("馬")
        .order_by("馬番")
    )

    問合規格 = 払戻問合規格(
        レースID=race_id,
        券種=券種_単勝,
        方式="single",
        選択番号=[[e.馬番 for e in entries]],
        単価=100,
    )
    単勝払戻額_dict = {
        買い目[0]: 払戻額
        for 買い目, 払戻額 in zip(問合規格.原子馬券買目_list(), 払戻計算(問合規格))
    }
    for e in entries:
        e.単勝オッズ = 単勝払戻額_dict[e.馬番]/100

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
            "is_organizer": 利用者_obj.id == race_obj.開催者_id,
        },
    )

@login_required
def 馬券履歴(request):
    """現在の利用者の馬券購入履歴一覧（親テーブル単位）"""
    利用者_obj = get_現登録者(request)
    histories = (
        馬券購入履歴.objects.filter(購入者=利用者_obj)
        .select_related("レース")
        .order_by("-id")
    )
    return render(
        request,
        "baken/history.html",
        {
            "user_obj": 利用者_obj,
            "histories": histories,
        },
    )




@require_POST
def 買目払戻倍率(request, race_id: str):
    """買目かご追加時の現在払戻倍率（単点: oo倍 / 複数点: oo~xx倍）を返す"""
    payload = json.loads(request.body.decode("utf-8"))
    単価 = max(100, int(payload.get("単価", 100)))
    問合規格 = 払戻問合規格(
        レースID=race_id,
        券種=int(payload["券種コード"]),
        方式=str(payload["方式コード"]),
        選択番号=[[int(n) for n in col] for col in payload["選択番号"]],
        単価=単価,
    )
    払戻額_list = 払戻計算(問合規格)
    if not 払戻額_list:
        return JsonResponse({"odds_text": "-"})

    倍率_list = [round(p / 単価, 1) for p in 払戻額_list]
    最小倍率 = min(倍率_list)
    最大倍率 = max(倍率_list)
    odds_text = (
        f"{最小倍率:.1f}倍"
        if len(倍率_list) == 1 or 最小倍率 == 最大倍率
        else f"{最小倍率:.1f}~{最大倍率:.1f}倍"
    )
    return JsonResponse({"odds_text": odds_text})
