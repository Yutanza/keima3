from django.db import models

from account.models import 登録者

# Create your models here.
class 銀行(models.Model):
    """登録者ごとの口座残高と借入を管理するDB設計器"""
    利用者 = models.OneToOneField(
        登録者,
        on_delete=models.CASCADE,
        related_name="銀行口座",
    )
    保有額 = models.BigIntegerField(default=0)
    借入額 = models.BigIntegerField(default=0)
    # 当面は凍結し、将来の新競馬場建設時の拡張余地として保持
    KRA債保有額 = models.BigIntegerField(default=0)

    class Meta:
        db_table = "銀行"
        verbose_name = "銀行"
        verbose_name_plural = "銀行"

    def __str__(self) -> str:
        return f"{self.利用者.名前}の口座（保有:{self.保有額}）"




