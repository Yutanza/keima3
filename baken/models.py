from django.db import models
from account.models import 登録者
from race.models import レース

設定控除率: float = 0.8

券種名_dict: dict[int, str] = {
    1: "単勝",
    2: "複勝",
    3: "枠連",
    4: "馬連",
    5: "ワイド",
    6: "馬単",
    7: "3連複",
    8: "3連単",
}

方式名_dict: dict[str, str] = {
    "single": "通常",
    "formation": "通常／フォーメーション",
    "nagashi": "ながし",
    "box": "ボックス",
}


class 券種選択肢(models.IntegerChoices):
    単勝 = 1, "単勝"
    複勝 = 2, "複勝"
    枠連 = 3, "枠連"
    馬連 = 4, "馬連"
    ワイド = 5, "ワイド"
    馬単 = 6, "馬単"
    三連複 = 7, "3連複"
    三連単 = 8, "3連単"


class 方式選択肢(models.TextChoices):
    通常 = "single", "通常"
    フォーメーション = "formation", "通常／フォーメーション"
    ながし = "nagashi", "ながし"
    ボックス = "box", "ボックス"


class 精算状態選択肢(models.TextChoices):
    未確定 = "未確定", "未確定"
    的中 = "的中", "的中"
    外れ = "外れ", "外れ"
    払戻済 = "払戻済", "払戻済"


class 馬券購入履歴(models.Model):
    """マークシート単位（1投票操作）の購入履歴を管理する親DB設計器"""

    精算状態選択肢 = 精算状態選択肢
    券種選択肢 = 券種選択肢
    方式選択肢 = 方式選択肢

    購入者 = models.ForeignKey(
        登録者,
        on_delete=models.CASCADE,
        related_name="購入履歴一覧",
    )
    レース = models.ForeignKey(
        レース,
        on_delete=models.CASCADE,
        related_name="レース購入履歴一覧",
    )
    券種 = models.IntegerField(
        choices=券種選択肢.choices,
        default=券種選択肢.単勝,
    )
    方式 = models.CharField(
        max_length=20,
        choices=方式選択肢.choices,
        default=方式選択肢.通常,
    )
    選択内容 = models.JSONField(default=list)
    点数 = models.IntegerField()
    単価 = models.IntegerField()
    合計購入額 = models.IntegerField()
    合計払戻額 = models.IntegerField(default=0)
    精算状態 = models.CharField(
        max_length=10,
        choices=精算状態選択肢.choices,
        default=精算状態選択肢.未確定,
    )
    購入日時 = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "馬券購入履歴"
        verbose_name = "馬券購入履歴"
        verbose_name_plural = "馬券購入履歴"

    def __str__(self) -> str:
        return f"{self.購入者.名前} / {self.レース.レースID} / {self.券種名}({self.点数}点)"

    @property
    def 券種名(self) -> str:
        return 券種名_dict.get(self.券種, str(self.券種))

    @property
    def 方式名(self) -> str:
        return 方式名_dict.get(self.方式, self.方式)

    @property
    def 選択内容表示(self) -> str:
        単位 = "枠" if self.券種 == 券種選択肢.枠連 else ""
        return " / ".join(
            ", ".join(f"{n}{単位}" for n in col) for col in self.選択内容
        )


class 馬券購入(models.Model):
    """オッズ計算・精算エンジンが扱う最小買い目単位の子DB設計器"""

    精算状態選択肢 = 精算状態選択肢
    券種選択肢 = 券種選択肢
    方式選択肢 = 方式選択肢

    購入履歴 = models.ForeignKey(
        馬券購入履歴,
        on_delete=models.CASCADE,
        related_name="明細一覧",
        null=True,
        blank=True,
    )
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
    券種 = models.IntegerField(
        choices=券種選択肢.choices,
        default=券種選択肢.単勝,
    )
    # 馬番（または枠番）の配列 [int] を格納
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
