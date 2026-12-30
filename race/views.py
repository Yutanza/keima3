from datetime import date

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from account.views import get_現登録者
from django.contrib.auth.decorators import login_required
from baken.engine.kaime import 払戻計算, 券種_単勝
from baken.engine.protcol import 払戻問合規格
from baken.engine.kaisasae import 買支実行
from baken.engine.seisan import 払戻確定,私催払戻確定
from baken.models import 馬券購入履歴, 券種名_dict
from race.engine.race_run import レース結果確定保存,賞金確定
from race.engine.saigen_yosoku import レース統計計算機
from race.forms import レース枠検索Form, 私催レース編集Form
from race.models import レース, レースTb, 馬
from race.syussou_junbi.syussou_sakusei import error_出走上限超過, 出走確定, 私催作成, 私催出走登録


def race_list_create(request):
    """レース一覧表示および私催レース枠の検索遷移"""
    today = date.today()
    default_data = {
        "開催年": today.year,
        "開催月": today.month,
        "開催日": today.day,
        "競馬場ID": レース.競馬場選択肢.東京,
    }

    if "開催年" in request.GET:
        search_form = レース枠検索Form(request.GET)
        if search_form.is_valid():
            d = search_form.cleaned_data
            return redirect(
                "race:private_slots",
                year=d["開催年"],
                month=d["開催月"],
                day=d["開催日"],
                track_id=d["競馬場ID"],
            )
    else:
        search_form = レース枠検索Form(initial=default_data)

    races = レース.objects.order_by("-レースID")
    return render(
        request,
        "race/race_list.html",
        {
            "search_form": search_form,
            "races": races,
        },
    )


def private_race_slots(request, year: int, month: int, day: int, track_id: str):
    """指定日・指定競馬場の全288枠（横:0〜23時 × 縦:5分刻み12行）を表示"""
    track = レース.競馬場選択肢(track_id)
    target_date = date(year, month, day)

    prefix = f"{year:04d}{month:02d}{day:02d}{track.value}"
    booked_dict = {
        int(r.レースID[-3:]): r
        for r in レース.objects.filter(レースID__startswith=prefix)
    }

    hours = list(range(24))
    minute_rows = []
    for minute in range(0, 60, 5):
        cells = []
        for hour in hours:
            slot = hour * 12 + (minute // 5)
            cells.append(
                {
                    "slot": slot,
                    "label": f"{hour:02d}:{minute:02d}",
                    "race": booked_dict.get(slot),
                }
            )
        minute_rows.append({"minute": f"{minute:02d}", "cells": cells})

    return render(
        request,
        "race/private_race_slots.html",
        {
            "year": year,
            "month": month,
            "day": day,
            "target_date": target_date,
            "track_id": track.value,
            "track_name": track.label,
            "hours": hours,
            "minute_rows": minute_rows,
        },
    )


from django.contrib.auth.decorators import login_required
@login_required
def private_race_create(
    request, year: int, month: int, day: int, slot: int, track_id: str
):
    """選択した1枠の私催レース予約フォーム表示および登録処理"""
    track = レース.競馬場選択肢(track_id)
    creator = 私催作成(
        開催年=year,
        開催月=month,
        開催日=day,
        開催五分枠=slot,
        開催者=get_現登録者(request),
        競馬場ID=track,
    )
    hour, minute = divmod(slot * 5, 60)

    context = {
        "year": year,
        "month": month,
        "day": day,
        "slot": slot,
        "time_label": f"{hour:02d}:{minute:02d}",
        "track_id": track.value,
        "track_name": track.label,
        "race_id": creator.規格.レースID,
        "result_status": None,
        "result_message": "",
    }

    if request.method == "POST":
        form = 私催レース編集Form(request.POST, initial=creator.私催予約用_dict())
        try:
            if not form.is_valid():
                error_message = form.errors.as_text()
                context["result_status"] = "error"
                context["result_message"] = (
                    f"私催レースを作成できませんでした（{error_message}）"
                )
            else:
                race, created = creator.私催登録(form.cleaned_data)
                if created:
                    context["result_status"] = "success"
                    context["result_message"] = "私催レースを予約・登録しました"
                    context["created_race"] = race
                else:
                    context["result_status"] = "error"
                    context["result_message"] = (
                        "私催レースを作成できませんでした（すでに枠が埋まっています）"
                    )
        except Exception as e:
            context["result_status"] = "error"
            context["result_message"] = f"私催レースを作成できませんでした（{e}）"
    else:
        form = 私催レース編集Form(initial=creator.私催予約用_dict())

    context["form"] = form
    return render(request, "race/private_race_form.html", context)


def race_entry(request, race_id: str):
    """出走募集中レースの出走馬一覧・出走登録ページ"""
    race_obj = get_object_or_404(レース.objects.select_related("開催者"), レースID=race_id)
    entries = list(
        レースTb.objects.filter(レース=race_obj)
        .select_related("馬", "馬__馬主")
        .order_by("馬番")
    )

    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect("account_login")
        horse_obj = get_object_or_404(
            馬, 馬_id=request.POST.get("horse_id"), 馬主=get_現登録者(request)
        )
        try:
            私催出走登録(race_id, horse_obj)
            messages.success(request, f"{horse_obj.馬名} を出走登録しました。")
        except error_出走上限超過 as e:
            messages.error(request, str(e))
        return redirect("race:entry", race_id=race_id)

    登録済馬id_list = [e.馬_id for e in entries]
    my_horses = (
        get_現登録者(request).所有馬一覧.exclude(馬_id__in=登録済馬id_list)
        if request.user.is_authenticated
        else 馬.objects.none()
    )

    return render(
        request,
        "race/race_entry.html",
        {
            "race": race_obj,
            "entries": entries,
            "my_horses": my_horses,
            "is_organizer": request.user.is_authenticated
            and request.user.id == race_obj.開催者_id,
        },
    )


@login_required
def レース自動出走確定(request, race_id: str):
    """開催者による自動出走確定（不足枠補充・枠番付与・事前予測・買支）"""
    if request.method == "POST":
        race_obj = get_object_or_404(レース, レースID=race_id)
        if race_obj.開催者_id == get_現登録者(request).id:
            出走確定(race_id)
            messages.success(request, "出走馬が確定し、投票受付を開始しました。")
            return redirect("baken:entry", race_id=race_id)
    return redirect("race:entry", race_id=race_id)


@login_required
def race_run(request, race_id: str):
    """確定済みレースの発走（未買支なら買支・結果確定・馬券精算）"""
    if request.method == "POST":
        race_obj = get_object_or_404(レース, レースID=race_id)
        if race_obj.開催者_id != get_現登録者(request).id:
            return redirect("baken:entry", race_id=race_id)
        if not 馬券購入履歴.objects.filter(レース=race_obj, 購入者_id=9999).exists():
            買支実行(race_id)
        レース結果確定保存(race_id)
        if race_obj.開催者_id == 0:
            払戻確定(race_id).確定()
        else:
            私催払戻確定(race_id).確定()
        賞金確定(race_id)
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

    単勝問合規格 = 払戻問合規格(
        レースID=race_id,
        券種=券種_単勝,
        方式="single",
        選択番号=[[e.馬番 for e in entries]],
        単価=100,
    )
    単勝払戻額_dict = {
        買い目[0]: 払戻額
        for 買い目, 払戻額 in zip(単勝問合規格.原子馬券買目_list(), 払戻計算(単勝問合規格))
    }
    for e in entries:
        e.単勝オッズ = 単勝払戻額_dict[e.馬番]/100

    payout_rows = []
    if race_obj.状態 == レース.状態選択肢.終了 and len(entries) >= 3:
        for 問合規格 in 払戻確定.build_的中問合規格_list(race_id, entries):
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
