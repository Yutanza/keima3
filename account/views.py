
# Create your views here.
from django.shortcuts import redirect, render
from account.models import 登録者
from bank.models import 銀行


def get_current_torokusha(request) -> 登録者:
    """セッションから現在の利用者を特定し、未設定なら一般登録者（id>0）を返す"""
    torokusha_id = request.session.get("torokusha_id")
    if torokusha_id is not None:
        user_obj = 登録者.objects.filter(id=torokusha_id).first()
        if user_obj:
            return user_obj

    user_obj = 登録者.objects.filter(id__gt=0).order_by("id").first()
    if user_obj is None:
        user_obj = 登録者.objects.create(id=1, 名前="テスト馬主")
    銀行.objects.get_or_create(利用者=user_obj, defaults={"保有額": 100000})
    request.session["torokusha_id"] = user_obj.id
    return user_obj


def account_mypage(request):
    """マイページ：利用者情報・所有馬・購入履歴のサマリー表示"""
    利用者_obj = get_current_torokusha(request)
    全利用者_list = 登録者.objects.filter(id__gt=0).order_by("id")
    口座_obj, _ = 銀行.objects.get_or_create(利用者=利用者_obj)

    return render(
        request,
        "account/mypage.html",
        {
            "user_obj": 利用者_obj,
            "all_users": 全利用者_list,
            "bank_obj": 口座_obj,
            "horses": 利用者_obj.所有馬一覧.all(),
        },
    )


def account_switch(request):
    """操作対象の利用者をセッション上で切り替える"""
    if request.method == "POST":
        target_id = int(request.POST.get("torokusha_id", 1))
        request.session["torokusha_id"] = target_id
    return redirect("account:mypage")
