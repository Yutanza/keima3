from django.db import models
from account.models import 登録者
from race.models import レース


# Create your models here.
class 馬券購入(models.Model):
    """馬券の購入明細と精算状態を管理するDB設計器"""

    class 精算状態選択肢(models.TextChoices):
        未確定 = "未確定", "未確定"
        的中 = "的中", "的中"
        外れ = "外れ", "外れ"
        払戻済 = "払戻済", "払戻済"

    購入者 = models.ForeignKey(
        登録者,
        on_delete=models.CASCADE,
        related_name="購入馬券一覧",
    )
    レース = models.ForeignKey(
        レース,
        on_delete=models.CASCADE,
        related_name="関連馬券一覧",
    )
    券種 = models.IntegerField()
    # 馬番の配列 [int] を格納
    買い目 = models.JSONField(default=list)
    購入額 = models.IntegerField()
    払戻額 = models.IntegerField(default=0)
    精算状態 = models.CharField(
        max_length=10,
        choices=精算状態選択肢.choices,
        default=精算状態選択肢.未確定,
    )

    class Meta:
        db_table = "馬券購入"
        verbose_name = "馬券購入"
        verbose_name_plural = "馬券購入"

    def __str__(self) -> str:
        return f"{self.購入者.名前} / {self.レース.レースID} / 券種:{self.券種}"
