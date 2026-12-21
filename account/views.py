
# Create your views here.
from django.shortcuts import redirect, render
from account.models import 登録者
from bank.models import 銀行


def get_現登録者(request) -> 登録者:
    """交信単位(Session)から現在の利用者を特定し、未設定なら一般登録者（id>0）を返す"""
    登録者_id = request.session.get("torokusha_id")
    if 登録者_id is not None:
        登録_obj = 登録者.objects.filter(id=登録者_id).first()
        if 登録_obj:
            return 登録_obj

    登録_obj = 登録者.objects.filter(id__gt=0).order_by("id").first()
    if 登録_obj is None:
        登録_obj = 登録者.objects.create(id=1, username="test_owner",名前="テスト馬主")
    銀行.objects.get_or_create(利用者=登録_obj, defaults={"保有額": 100000})
    request.session["torokusha_id"] = 登録_obj.id
    return 登録_obj


def 登録表示(request):
    """マイページ：利用者情報・所有馬・購入履歴の全体表示"""
    利用者_obj = get_現登録者(request)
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


def 登録切替(request):
    """操作対象の利用者を交信単位上で切り替える"""
    if request.method == "POST":
        切替対象_id = int(request.POST.get("torokusha_id", 1))
        request.session["torokusha_id"] = 切替対象_id
    return redirect("account:mypage")
