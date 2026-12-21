
# Create your views here.
from django.contrib import messages
from django.db import transaction
from django.shortcuts import redirect, render
from account.views import get_現登録者
from django.contrib.auth.decorators import login_required
from bank.models import 銀行


@login_required
def bank_index(request):
    """KRA銀行：残高・借入状況の表示"""
    利用者_obj = get_現登録者(request)
    口座_obj, _ = 銀行.objects.get_or_create(利用者=利用者_obj)

    return render(
        request,
        "bank/index.html",
        {
            "user_obj": 利用者_obj,
            "bank_obj": 口座_obj,
        },
    )


@login_required
@transaction.atomic
def bank_trade(request):
    """借入および返済の実行"""
    if request.method != "POST":
        return redirect("bank:index")

    利用者_obj = get_現登録者(request)
    口座_obj = 銀行.objects.select_for_update().get(利用者=利用者_obj)
    action_str = request.POST.get("action")
    金額_int = max(0, int(request.POST.get("amount", 0)))

    if action_str == "borrow" and 金額_int > 0:
        口座_obj.保有額 += 金額_int
        口座_obj.借入額 += 金額_int
        口座_obj.save(update_fields=["保有額", "借入額"])
        messages.success(request, f"{金額_int:,}円を借り入れました。")

    elif action_str == "repay" and 金額_int > 0:
        返済可能額_int = min(金額_int, 口座_obj.保有額, 口座_obj.借入額)
        口座_obj.保有額 -= 返済可能額_int
        口座_obj.借入額 -= 返済可能額_int
        口座_obj.save(update_fields=["保有額", "借入額"])
        messages.success(request, f"{返済可能額_int:,}円を返済しました。")

    return redirect("bank:index")
