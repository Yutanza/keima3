
# Create your models here.
from django.db import models

from typing import Any



# Create your models here.


class 登録者(models.Model):
    """利用者およびKRA公式口座（ID=0）を表すDB設計器"""
    名前 = models.CharField(max_length=100)

    class Meta:
        db_table = "登録者"
        verbose_name = "登録者"
        verbose_name_plural = "登録者"

    def __str__(self) -> str:
        return f"{self.id}: {self.名前}"


class 馬(models.Model):
    """競走馬の能力値と所属、および固有の脚質曲線を管理するDB設計器"""

    class 所属区分選択肢(models.TextChoices):
        KRA所属 = "所属", "KRA所属"
        一般 = "一般", "一般"

    class 性別選択肢(models.IntegerChoices):
        牡 = 0, "牡"
        牝 = 1, "牝"
        セ = 2, "セ"

    馬_id = models.CharField(max_length=20, primary_key=True, verbose_name="馬ID")
    馬名 = models.CharField(max_length=100)
    # AI自動生成馬は ID=0 の登録者（KRA公式）へ紐づける
    馬主 = models.ForeignKey(
        登録者,
        on_delete=models.CASCADE,
        related_name="所有馬一覧",
    )
    年齢 = models.IntegerField()
    馬体重 = models.FloatField(null=True, blank=True, verbose_name="馬体重",default=467.5)
    性別 = models.IntegerField(choices=性別選択肢.choices)
    # 脚質 = models.FloatField(help_text="0:逃げ, 1:先行, 2:差し, 3:追込（小数指定可）")
    スピード = models.FloatField()
    持久力 = models.FloatField()
    勝負根性 = models.FloatField()
    KRA所属区分 = models.CharField(
        max_length=10,
        choices=所属区分選択肢.choices,
        default=所属区分選択肢.一般,
    )
    月間総合得点 = models.IntegerField(default=0)

    # protcol.py（技能値入力規格）と完全一致させた曲線係数
    出走前曲線係数_序盤 = models.FloatField(default=1.0)
    出走前曲線係数_中盤 = models.FloatField(default=1.0)
    出走前曲線係数_終盤 = models.FloatField(default=1.0)

    class Meta:
        db_table = "馬"
        verbose_name = "馬"
        verbose_name_plural = "馬"

    def __str__(self) -> str:
        return self.馬名

    def save(self, *args: Any, **kwargs: Any) -> None:
        if self.馬体重 is None:
            self.馬体重 = 455.0 if self.性別 == self.性別選択肢.牝 else 480.0
        super().save(*args, **kwargs)


class レース(models.Model):
    """公催・私催レースの開催条件と進行状態を管理するDB設計器"""

    class 状態選択肢(models.TextChoices):
        出走募集中 = "出走募集中", "出走募集中"
        確定 = "確定", "確定"
        終了 = "終了", "終了"

    class レース種別選択肢(models.IntegerChoices):
        ダート = 0, "ダート"
        芝 = 1, "芝"

    class 馬場選択肢(models.IntegerChoices):
        良 = 0, "良"
        稍重 = 1, "稍重"
        重 = 2, "重"
        不良 = 3, "不良"

    class 天気選択肢(models.IntegerChoices):
        晴 = 0, "晴"
        曇 = 1, "曇"
        小雨 = 2, "小雨"
        雨 = 3, "雨"
        小雪 = 4, "小雪"
        雪 = 5, "雪"

    class 周回方向選択肢(models.IntegerChoices):
        右 = 0, "右"
        左 = 1, "左"
        直線 = 2, "直線"

    # 例: 2026101204254 (日付8桁 + 競馬場2桁 + 5分枠3桁) の一意制限で重複開催を防止
    レースID = models.CharField(max_length=13, unique=True)
    レース名 = models.CharField(max_length=100, blank=True, default="")
    レース種別 = models.IntegerField(choices=レース種別選択肢.choices)
    距離 = models.IntegerField()
    馬場 = models.IntegerField(choices=馬場選択肢.choices)
    天気 = models.IntegerField(choices=天気選択肢.choices)
    周回方向 = models.IntegerField(choices=周回方向選択肢.choices)
    コーナー数 = models.IntegerField()
    出走数 = models.IntegerField(help_text="指定された出走枠数")
    # 開催予定日時 = models.DateTimeField()
    # 競馬場ID = models.IntegerField()
    # KRA主催レースは ID=0 の登録者（KRA公式）へ紐づける
    開催者 = models.ForeignKey(
        登録者,
        on_delete=models.CASCADE,
        related_name="主催レース一覧",
    )
    状態 = models.CharField(
        max_length=20,
        choices=状態選択肢.choices,
        default=状態選択肢.出走募集中,
    )
    # 追加賞金額 = models.IntegerField(default=0)

    class Meta:
        db_table = "レース"
        verbose_name = "レース"
        verbose_name_plural = "レース"

    def __str__(self) -> str:
        return f"{self.レース名} ({self.レースID})"


class レースTb(models.Model):
    """レースごとの出走馬情報と確定結果を格納するDB設計器"""
    レース = models.ForeignKey(
        レース,
        on_delete=models.CASCADE,
        related_name="出走明細一覧",
    )
    馬 = models.ForeignKey(
        馬,
        on_delete=models.CASCADE,
        related_name="出走履歴一覧",
    )
    枠 = models.IntegerField()
    馬番 = models.IntegerField()
    馬体重 = models.FloatField(verbose_name="馬体重")
    馬体重差 = models.FloatField(default=0.0)
    斤量 = models.FloatField(verbose_name="斤量")
    斤量差 = models.FloatField(default=0.0)

    # 以下、protcol.py（第3段階最終出力規格）と完全一致させた結果格納フィールド
    区間別着順 = models.JSONField(default=list, blank=True)
    予想着順 = models.IntegerField(null=True, blank=True)
    予測タイム = models.FloatField(null=True, blank=True)
    着差 = models.CharField(max_length=20, blank=True, default="")
    AIオッズ = models.FloatField(null=True, blank=True)
    # 獲得賞金 = models.IntegerField(default=0)

    class Meta:
        db_table = "レースTb"
        verbose_name = "レースTb"
        verbose_name_plural = "レースTb"
        constraints = [
            models.UniqueConstraint(fields=["レース", "馬"], name="unique_race_horse"),
            models.UniqueConstraint(fields=["レース", "馬番"], name="unique_race_number"),
        ]

    def __str__(self) -> str:
        return f"{self.レース.レースID} - {self.馬番}番 {self.馬.馬名}"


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




