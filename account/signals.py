# account/signals.py
from allauth.account.signals import user_signed_up as 新規登録通知
from django.dispatch import receiver

from bank.models import 銀行


@receiver(新規登録通知)
def 新規口座作成(sender, request, user, **kwargs):
    銀行.objects.get_or_create(利用者=user, defaults={"保有額": 100000})
