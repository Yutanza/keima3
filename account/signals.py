# account/signals.py
from allauth.account.signals import user_signed_up as 新規登録通知
from django.dispatch import receiver

from bank.models import 銀行
from race.syussou_junbi.kra_horse_register import 馬生成


@receiver(新規登録通知)
def 新規口座作成(sender, request, user, **kwargs):
    馬生成(user,1)
    銀行.objects.get_or_create(利用者=user, defaults={"保有額": 100000})
