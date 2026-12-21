# account/views.py
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from account.models import 登録者
from bank.models import 銀行


def get_現登録者(request) -> 登録者:
    return request.user


@login_required
def 登録表示(request):
    利用者_obj = get_現登録者(request)
    口座_obj, _ = 銀行.objects.get_or_create(利用者=利用者_obj)

    return render(
        request,
        "account/mypage.html",
        {
            "user_obj": 利用者_obj,
            "bank_obj": 口座_obj,
            "horses": 利用者_obj.所有馬一覧.all(),
        },
    )


# def 登録切替(request):
#     """操作対象の利用者を交信単位上で切り替える"""
#     if request.method == "POST":
#         切替対象_id = int(request.POST.get("torokusha_id", 1))
#         request.session["torokusha_id"] = 切替対象_id
#     return redirect("account:mypage")
