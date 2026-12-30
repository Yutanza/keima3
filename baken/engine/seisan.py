from decimal import Decimal
from django.db import transaction
from django.db.models import Sum

from baken.engine.kaime import (
    払戻計算,
    券種_単勝,
    券種_複勝,
    券種_枠連,
    券種_馬連,
    券種_ワイド,
    券種_馬単,
    券種_3連複,
    券種_3連単,
)
from baken.engine.protcol import 払戻問合規格
from baken.models import 馬券購入, 馬券購入履歴, 設定払戻率
from bank.models import 銀行
from bank.trade import 振込操作
from race.models import レース, レースTb


class 払戻確定:
    """払戻計算()から得た払戻額をもとに、親子テーブルと口座へ精算反映を行う基底クラス"""

    def __init__(self, レース_id_str: str) -> None:
        self.レース_id_str = レース_id_str
        self.race_obj = レース.objects.get(レースID=レース_id_str)

    @staticmethod
    def build_的中問合規格_list(
        レース_id_str: str, 着順確定_list: list[レースTb]
    ) -> list[払戻問合規格]:
        """確定着順リストから全8券種（1〜8）の払戻問合規格リストを生成する"""
        一着, 二着, 三着 = 着順確定_list[0], 着順確定_list[1], 着順確定_list[2]
        複勝対象数 = 2 if len(着順確定_list) <= 7 else 3
        上位3馬番_list = [一着.馬番, 二着.馬番, 三着.馬番]

        定義_list = [
            (券種_単勝, "single", [[一着.馬番]]),
            (券種_複勝, "single", [[e.馬番 for e in 着順確定_list[:複勝対象数]]]),
            (券種_枠連, "formation", [[一着.枠], [二着.枠]]),
            (券種_馬連, "formation", [[一着.馬番], [二着.馬番]]),
            (券種_ワイド, "box", [上位3馬番_list]),
            (券種_馬単, "formation", [[一着.馬番], [二着.馬番]]),
            (券種_3連複, "formation", [[一着.馬番], [二着.馬番], [三着.馬番]]),
            (券種_3連単, "formation", [[一着.馬番], [二着.馬番], [三着.馬番]]),
        ]

        return [
            払戻問合規格(
                レースID=レース_id_str,
                券種=券種,
                方式=方式,
                選択番号=選択番号,
                単価=100,
            )
            for 券種, 方式, 選択番号 in 定義_list
        ]

    @classmethod
    def get_確定払戻一覧(
        cls, レース_id_str: str, 着順確定_list: list[レースTb]
    ) -> dict[int, dict[tuple[int, ...], int]]:
        """全8券種の {券種: {的中買い目タプル: 100円あたり払戻額}} を返す"""
        払戻一覧: dict[int, dict[tuple[int, ...], int]] = {}
        for 問合規格 in cls.build_的中問合規格_list(レース_id_str, 着順確定_list):
            買い目_list = 問合規格.原子馬券買目_list()
            払戻額_list = 払戻計算(問合規格)
            払戻一覧[問合規格.券種] = {
                tuple(買い目): 払戻額
                for 買い目, 払戻額 in zip(買い目_list, 払戻額_list)
            }
        return 払戻一覧

    @transaction.atomic
    def 確定(self) -> None:
        """従来の一般馬券払戻処理"""
        着順確定_list = list(
            レースTb.objects.filter(レース=self.race_obj).order_by("予想着順", "馬番")
        )
        if len(着順確定_list) < 3:
            return

        確定払戻一覧 = self.get_確定払戻一覧(self.レース_id_str, 着順確定_list)

        未確定馬券_list = list(
            馬券購入.objects.filter(
                レース=self.race_obj, 精算状態=馬券購入.精算状態選択肢.未確定
            )
        )

        # 1. 子（馬券購入）の的中判定と払戻額保存
        払戻集計_dict: dict[int, int] = {}
        履歴別払戻_dict: dict[int, int] = {}

        for 馬券_obj in 未確定馬券_list:
            百円払戻額 = 確定払戻一覧.get(馬券_obj.券種, {}).get(tuple(馬券_obj.買い目))
            if 百円払戻額 is not None:
                馬券_obj.払戻額 = (馬券_obj.購入額 * 百円払戻額) // 100
                馬券_obj.精算状態 = 馬券購入.精算状態選択肢.払戻済
                払戻集計_dict[馬券_obj.購入者_id] = (
                    払戻集計_dict.get(馬券_obj.購入者_id, 0) + 馬券_obj.払戻額
                )
                if 馬券_obj.購入履歴_id is not None:
                    履歴別払戻_dict[馬券_obj.購入履歴_id] = (
                        履歴別払戻_dict.get(馬券_obj.購入履歴_id, 0) + 馬券_obj.払戻額
                    )
            else:
                馬券_obj.精算状態 = 馬券購入.精算状態選択肢.外れ

        if 未確定馬券_list:
            馬券購入.objects.bulk_update(
                未確定馬券_list, ["払戻額", "精算状態"], batch_size=500
            )

        # 2. 親（馬券購入履歴）へ合計払戻額・精算状態を集約保存
        未確定履歴_list = list(
            馬券購入履歴.objects.filter(
                レース=self.race_obj, 精算状態=馬券購入履歴.精算状態選択肢.未確定
            )
        )
        for 履歴_obj in 未確定履歴_list:
            履歴_obj.合計払戻額 = 履歴別払戻_dict.get(履歴_obj.id, 0)
            履歴_obj.精算状態 = (
                馬券購入履歴.精算状態選択肢.払戻済
                if 履歴_obj.合計払戻額 > 0
                else 馬券購入履歴.精算状態選択肢.外れ
            )
        if 未確定履歴_list:
            馬券購入履歴.objects.bulk_update(
                未確定履歴_list, ["合計払戻額", "精算状態"], batch_size=500
            )

        # 3. 一般利用者の口座へ払戻金を加算（買支アカウント id=9999 は除外）
        for 登録者_id, 払戻合計 in 払戻集計_dict.items():
            if 登録者_id == 9999:
                continue
            口座_obj, _ = 銀行.objects.select_for_update().get_or_create(
                利用者_id=登録者_id
            )
            口座_obj.保有額 += 払戻合計
            口座_obj.save(update_fields=["保有額"])



class 私催払戻確定(払戻確定):
    """私催レース用の払戻確定（一般払戻+出走支給手当+AI買支控除分額振込）"""

    @transaction.atomic
    def 確定(self) -> None:
        super().確定()

        # 1. 私催出走馬主への出走支給手当振込（開催費原資）
        手動出走_list = list(
            レースTb.objects.filter(
                レース=self.race_obj,
                is_自動出走=False,
            ).select_related("馬", "馬__馬主")
        )
        if 手動出走_list and self.race_obj.開催費 > 0:
            一頭あたり手当 = self.race_obj.開催費 // len(手動出走_list)
            if 一頭あたり手当 > 0:
                for entry in 手動出走_list:
                    振込操作(一頭あたり手当, entry.馬.馬主)

        # 2. 控除分額の開催者口座振込（AI買支＋一般購入を含む全馬券の購入総額 × 控除率）
        全購入総額 = (
            馬券購入.objects.filter(レース=self.race_obj).aggregate(
                total=Sum("購入額")
            )["total"]
            or 0
        )
        控除率 = Decimal("1") - Decimal(str(設定払戻率))
        控除分額 = int(Decimal(全購入総額) * 控除率)
        if 控除分額 > 0:
            振込操作(控除分額, self.race_obj.開催者)
