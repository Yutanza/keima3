from django.db import transaction

from account.models import 登録者
from bank.models import 銀行


class error_残高不足(Exception):
    """残高が不足している例外"""


@transaction.atomic
def 引落操作(引落額: int, 利用者: 登録者) -> None:
    """銀行口座から指定額を引き落とす"""
    口座_obj = 銀行.objects.select_for_update().get(利用者=利用者)

    if 口座_obj.保有額 < 引落額:
        raise error_残高不足(
            f"残高が不足しています（現在残高: {口座_obj.保有額:,}円）"
        )

    口座_obj.保有額 -= 引落額
    口座_obj.save(update_fields=["保有額"])


@transaction.atomic
def 振込操作(振込額: int, 利用者: 登録者) -> None:
    """銀行口座へ指定額を振り込む"""
    口座_obj = 銀行.objects.select_for_update().get(利用者=利用者)
    口座_obj.保有額 += 振込額
    口座_obj.save(update_fields=["保有額"])
