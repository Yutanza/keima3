from django.db import models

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
