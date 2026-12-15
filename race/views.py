from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from baken.engine.kaime import 払戻計算
from baken.engine.kaisasae import 買支実行
from baken.engine.seisan import build_的中問合規格_list, 払戻確定
from baken.models import 馬券購入履歴, 券種名_dict
from race.engine.race_run import レース結果確定保存
from race.engine.saigen_yosoku import レース統計計算機
from race.forms import レース開催Form
from race.models import レース, レースTb, 馬
from race.syussou_junbi.syussou_sakusei import レース出走作成


def race_list_create(request):
    """レース一覧表示および新規開催（出走確定まで）"""
    if request.method == "POST":
        form = レース開催Form(request.POST)
        if form.is_valid():
            race_obj = レース出走作成(**form.cleaned_data)
            messages.success(request, f"{race_obj.レース名}の出走表が確定しました。")
            return redirect("baken:entry", race_id=race_obj.レースID)
    else:
        form = レース開催Form()

    races = レース.objects.order_by("-レースID")
    return render(
        request,
        "race/race_list.html",
        {
            "form": form,
            "races": races,
        },
    )


def race_run(request, race_id: str):
    """確定済みレースの発走（未買支なら買支・結果確定・馬券精算）"""
    if request.method == "POST":
        race_obj = get_object_or_404(レース, レースID=race_id)
        if not 馬券購入履歴.objects.filter(レース=race_obj, 購入者_id=9999).exists():
            買支実行(race_id)
        レース結果確定保存(race_id)
        払戻確定(race_id)
        messages.success(request, "レースが終了し、着順と払戻が確定しました。")
    return redirect("race:result", race_id=race_id)


def race_result(request, race_id: str):
    """終了済みレースの着順・通過順・オッズ・払戻結果表示"""
    race_obj = get_object_or_404(レース, レースID=race_id)
    entries = list(
        レースTb.objects.filter(レース=race_obj)
        .select_related("馬")
        .order_by("予想着順", "馬番")
    )

    payout_rows = []
    if race_obj.状態 == レース.状態選択肢.終了 and len(entries) >= 3:
        for 問合規格 in build_的中問合規格_list(race_id, entries):
            買い目_list = 問合規格.原子馬券買目_list()
            払戻額_list = 払戻計算(問合規格)
            区切り = " → " if 問合規格.券種 in (1, 6, 8) else " - "
            結果明細_list = [
                {
                    "買い目表示": 区切り.join(str(n) for n in 買い目),
                    "払戻額": 払戻額,
                    "オッズ": round(払戻額 / 100, 1),
                }
                for 買い目, 払戻額 in zip(買い目_list, 払戻額_list)
            ]
            payout_rows.append(
                {
                    "券種名": 券種名_dict[問合規格.券種],
                    "明細一覧": 結果明細_list,
                }
            )

    return render(
        request,
        "race/result.html",
        {
            "race": race_obj,
            "entries": entries,
            "payout_rows": payout_rows,
        },
    )


def horse_detail(request, horse_id: str):
    """競走馬の能力指標と過去出走成績"""
    horse_obj = get_object_or_404(馬, 馬_id=horse_id)
    histories = horse_obj.出走履歴一覧.select_related("レース").order_by("-レース__レースID")

    style_code = レース統計計算機.判定_曲線脚質(
        horse_obj.出走前曲線係数_序盤,
        horse_obj.出走前曲線係数_中盤,
        horse_obj.出走前曲線係数_終盤,
    )

    return render(
        request,
        "race/horse_detail.html",
        {
            "horse": horse_obj,
            "histories": histories,
            "style_pos": style_code,
            "style_slots": range(4),
        },
    )
