from race.syussou_junbi.kra_horse_register import *


from django.core.management.base import BaseCommand
import numpy as np
import pandas as pd
# 通常のDjangoアプリと同じ感覚でモデルや他ファイルをインポートできます


class Command(BaseCommand):
    help = "データの集計・学習処理を実行します"

    #出走表を作る前段階を、一通り整備します
    def handle(self, *args, **options):
        # ここに「実行.py」のメイン処理を書く
        self.stdout.write(self.style.SUCCESS("kra所属馬の保存処理を開始します"))

        # ... 実際の処理 ...
        KRA馬不足分登録()

        self.stdout.write(self.style.SUCCESS("処理が完了しました！"))
