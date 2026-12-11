import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

if __name__ == "__main__" and not os.environ.get("DJANGO_SETTINGS_MODULE"):
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "keima3.settings")
    import django

    django.setup()


from race.models import レース, レースTb
from race.engine.protcol import レース入力規格, 技能値入力規格
from race.engine.saigen_yosoku import (
    merge_馬技能値,
    レース再現設定,
    レース予測器,
    レース再現器,
)


def レース実行保存(レース_id_str: str) -> None:
    # ① Modelから対象レースの出走明細を馬・レース情報ごと一括取得
    race = レース.objects.get(レースID=レース_id_str)
    出走_list = list(
        レースTb.objects.filter(レース=race)
        .select_related("馬")
        .order_by("馬番")
    )
    race_id_int = int(race.レースID)
    n = len(出走_list)

    レース_spec = レース入力規格(
        レースID=[race_id_int] * n,
        馬番=[e.馬番 for e in 出走_list],
        レース種別=[race.レース種別] * n,
        距離=[race.距離] * n,
        枠=[e.枠 for e in 出走_list],
        年齢=[e.馬.年齢 for e in 出走_list],
        性別=[e.馬.性別 for e in 出走_list],
        馬体重差=[e.馬体重差 for e in 出走_list],
        斤量差=[e.斤量差 for e in 出走_list],
        天気=[race.天気] * n,
        馬場=[race.馬場] * n,
        周回方向=[race.周回方向] * n,
        コーナー数=[race.コーナー数] * n,
    )

    技能値_spec = 技能値入力規格(
        レースID=[race_id_int] * n,
        馬番=[e.馬番 for e in 出走_list],
        スピード=[e.馬.スピード for e in 出走_list],
        持久力=[e.馬.持久力 for e in 出走_list],
        勝負根性=[e.馬.勝負根性 for e in 出走_list],
        出走前曲線係数_序盤=[e.馬.出走前曲線係数_序盤 for e in 出走_list],
        出走前曲線係数_中盤=[e.馬.出走前曲線係数_中盤 for e in 出走_list],
        出走前曲線係数_終盤=[e.馬.出走前曲線係数_終盤 for e in 出走_list],
    )

    # ② 完成済みの再現予測エンジンに通す
    第1段階_spec = merge_馬技能値(レース_spec, 技能値_spec)
    基本_spec, 区間_spec = レース予測器().予測実行(第1段階_spec)
    結果_spec = レース再現器(レース再現設定()).レース再現実行(基本_spec, 区間_spec)

    # ③ 着順ソートされた出力を馬番で引き当ててModelへ一括保存
    entry_by_umaban = {e.馬番: e for e in 出走_list}
    for i, umaban in enumerate(結果_spec.馬番):
        target = entry_by_umaban[umaban]
        target.区間別着順 = 結果_spec.区間別着順[i]
        target.予想着順 = 結果_spec.予想着順[i]
        target.予測タイム = 結果_spec.予測タイム[i]
        target.着差 = 結果_spec.着差[i]
        target.AIオッズ = 結果_spec.AIオッズ[i]

    レースTb.objects.bulk_update(
        出走_list,
        ["区間別着順", "予想着順", "予測タイム", "着差", "AIオッズ"],
    )
    race.状態 = レース.状態選択肢.終了
    race.save(update_fields=["状態"])

if __name__ == "__main__":
    race_id_list=["2026120701001","2026120701002","2026120701003"]
    for race_id in race_id_list:
        レース実行保存(race_id)
