import os
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

# 開発ルート（keima直下）を探索経路へ追加（gakusyu配下のインポートより先に実行）
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

# 独立実行時のDjango環境初期化
if __name__ == "__main__" and not os.environ.get("DJANGO_SETTINGS_MODULE"):
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "keima3.settings")
    import django

    django.setup()

# from gakusyu.gScray import 判定_曲線脚質
from race.engine.protcol import (
    レース入力規格,
    技能値入力規格,
    第1段階出口規格,
    第2段階基本出口規格,
    第2段階区間出口規格,
    第3段階最終出力規格,
)

from race.engine.yosoku import 予測器
from baken.models import 設定払戻率

@dataclass(frozen=True)
class レース再現設定:
    """各種係数および学習モデルが要求する特徴量列を管理する設定クラス"""
    払戻率掛け目: float = 設定払戻率
    偏差値下限: float = 1.0
    上位タイム圧縮乗数: float = 0.5
    下位タイム拡大掛け目: float = 1.35


def merge_馬技能値(
        レース_spec: レース入力規格,
        技能値_spec: 技能値入力規格,
    ) -> 第1段階出口規格:
        """出走表規格と馬技能値規格をレースID・馬番で結合し、第1段階出口規格を返す"""
        結合_df = pd.merge(
            レース_spec.to_df(),
            技能値_spec.to_df(),
            on=["レースID", "馬番"],
            how="left",
        )
        return 第1段階出口規格.from_df(結合_df)


class レース統計計算機:
    """純粋な数理計算だけを切り出した計算クラス"""
    @staticmethod
    def 判定_曲線脚質(
        序盤係数_float: float, 中盤係数_float: float, 終盤係数_float: float
    ) -> int:
        """馬固有の偏差重量曲線係数から固有脚質を判定する（0:逃げ, 1:先行, 2:差し, 3:追込）"""
        道中位置指標_float = 0.6 * 序盤係数_float + 0.4 * 中盤係数_float

        if 序盤係数_float >= 1.15 and 道中位置指標_float >= 1.14:
            return 0
        elif 道中位置指標_float >= 1.04:
            return 1
        elif 道中位置指標_float >= 0.90:
            return 2
        return 3

    @staticmethod
    def calc_偏差重量(各レース: pd.Series, 下限値: float = 1.0) -> pd.Series:
        出走数_N = len(各レース)
        標準偏差 = 各レース.std(ddof=0)
        if 標準偏差 == 0:
            偏差値 = pd.Series([50.0] * 出走数_N, index=各レース.index)
        else:
            偏差値 = 50.0 + 10.0 * (各レース - 各レース.mean()) / 標準偏差
        偏差値 = 偏差値.clip(lower=下限値)
        return (偏差値 / 偏差値.sum()) * 出走数_N

    @staticmethod
    def calc_正規化(各レース: pd.Series) -> pd.Series:
        出走数_N = len(各レース)
        合計値 = 各レース.sum()
        if 合計値 == 0:
            return pd.Series([1.0] * 出走数_N, index=各レース.index)
        return 各レース / 合計値 * 出走数_N

    @staticmethod
    def calc_着差表記(タイム差: float) -> str:
        """走破タイム差を競馬の着差表記へ変換する"""
        if タイム差 <= 0.0:
            return ""
        elif タイム差 <= 0.02:
            return "ハナ"
        elif タイム差 <= 0.05:
            return "アタマ"
        elif タイム差 <= 0.10:
            return "クビ"

        馬身 = タイム差 / 0.16
        if 馬身 >= 10.0:
            return "大差"

        整数部 = int(馬身)
        端数 = 馬身 - 整数部
        if 端数 < 0.125:
            分数 = ""
        elif 端数 < 0.375:
            分数 = "1/4"
        elif 端数 < 0.625:
            分数 = "1/2"
        elif 端数 < 0.875:
            分数 = "3/4"
        else:
            整数部 += 1
            分数 = ""

        return f"{整数部} {分数}".strip() if 整数部 > 0 else 分数


class レース予測器:
    """学習済みモデルの管理と推論を担当する窓口クラス"""

    def __init__(
        self,):
        self.model_kitai = 予測器("期待実力")
        self.model_kekka = 予測器("結果実力")
        self.model_time_mean = 予測器("タイム平均")
        self.model_time_std = 予測器("タイム標準偏差")

    

    def 予測実行(
        self,
        stage1_spec: 第1段階出口規格,
    ) -> tuple[第2段階基本出口規格, 第2段階区間出口規格]:
        """第1段階出口規格を受け取り、(第2段階基本出口規格, 第2段階区間出口規格) を返す"""
        基本_df = stage1_spec.to_df()
        出走数_N = len(基本_df)

        # 3つの技能値の積×100を戦闘力（期待実力値）として算出
        戦闘力 = 基本_df["スピード"] * 基本_df["持久力"] * 基本_df["勝負根性"] * 100.0
        基本_df["期待実力値"] = 戦闘力.clip(1.0, 100.0).round(2)

        # 馬の固有曲線係数から脚質を判定し、学習器の入力列および展開指標へ反映
        固有脚質_sr = 基本_df.apply(
            lambda r: レース統計計算機.判定_曲線脚質(
                float(r["出走前曲線係数_序盤"]),
                float(r["出走前曲線係数_中盤"]),
                float(r["出走前曲線係数_終盤"]),
            ),
            axis=1,
        )
        # 基本_df["脚質"] = 固有脚質_sr
        基本_df["逃げ馬頭数"] = int((固有脚質_sr == 0).sum())
        基本_df["先行馬割合"] = round((固有脚質_sr == 1).sum() / 出走数_N, 4)
        基本_df["内枠逃げ馬数"] = 基本_df["枠"].apply(
            lambda 自枠: int(((基本_df["枠"] < 自枠) & (固有脚質_sr == 0)).sum())
        )

        # レース従属変数からレース全体の基準平均タイムとタイム標準偏差を予測
        X_レース従属 = 基本_df.iloc[[0]] #←予測では1行しか使わない
        基本_df["予測平均タイム"] = float(self.model_time_mean.予測実行(X_レース従属)[0])#←予測結果は一つだが、配列形式なので、索引番号で取り出す必要がある
        基本_df["予測タイム標準偏差"] = float(self.model_time_std.予測実行(X_レース従属)[0])

        # 期待実力を予測（後続の区間展開行へ継承するため縦展開前に算出）
        基本_df["期待実力予測"] = self.model_kitai.予測実行(基本_df)

        # 各馬を総区間数（コーナー数 + 1）分に縦展開して区間ごとの偏差重量を予測
        総区間数_N = int(基本_df["コーナー数"].max()) + 1
        展開_list = []
        for 馬識別_Idx, row in 基本_df.iterrows():
            for 区間番号 in range(1, 総区間数_N + 1):
                新行 = row.to_dict()
                新行["馬識別_Idx"] = 馬識別_Idx
                新行["区間番号"] = 区間番号
                新行["レース進行度"] = 区間番号 / 総区間数_N
                展開_list.append(新行)

        区間_df = pd.DataFrame(展開_list)

        区間_df["結果実力予測"] = self.model_kekka.予測実行(区間_df)

        # 区間番号ごとにレース内平均が1.0になるよう再正規化
        区間_df["結果実力予測"] = 区間_df.groupby("区間番号")["結果実力予測"].transform(
            レース統計計算機.calc_正規化
        )

        #段階ごとに、出口dfの規格統一を保証
        return (
            第2段階基本出口規格.from_df(基本_df),
            第2段階区間出口規格.from_df(区間_df),
        )


class レース再現器:
    """予測再現全体の進行を統括するクラス"""

    def __init__(self, 設定: レース再現設定):
        self.設定 = 設定

    def レース再現実行(
        self,
        基本_spec: 第2段階基本出口規格,
        区間_spec: 第2段階区間出口規格,
    ) -> 第3段階最終出力規格:
        """第2段階の2規格を受け取り、純化された第3段階最終出力規格を返す"""
        df = 基本_spec.to_df()
        区間_df = 区間_spec.to_df()
        出走数_N = len(df)

        # 期待実力予測値から対数逆変換でAIオッズを復元
        生オッズ = np.exp(((100.0 - df["期待実力予測"].clip(1.0, 100.0)) / 99.0) * np.log(200.0))
        仮支持率 = 1.0 / 生オッズ
        AI支持率 = 仮支持率 / 仮支持率.sum()
        df["AIオッズ"] = (self.設定.払戻率掛け目 / AI支持率).clip(lower=1.1).round(1)

        総区間数_N = int(df["コーナー数"].max()) + 1

        # レース全体の展開速度揺らぎ（w）と馬ごとの当日の出来揺らぎ（u）
        レース別乱数_w = np.random.uniform(0, 1)
        全体ペース係数 = (51.0 - 2.0 * レース別乱数_w) / 50.0
        馬別乱数_u = np.random.uniform(0, 1, size=出走数_N)

        区間別着順_list: list[list[int]] = [[] for _ in range(出走数_N)]

        # 第1区間〜最終区間まで区間偏差重量を並べて通過順位を確定
        for n in range(1, 総区間数_N + 1):
            現区間_df = 区間_df[区間_df["区間番号"] == n].sort_values("馬識別_Idx")
            区間偏差重量 = 現区間_df["結果実力予測"].to_numpy(dtype=float)

            # その区間だけの微細な位置取り揺らぎ（0.96倍〜1.04倍）
            区間別乱数_v = np.random.uniform(0, 1, size=出走数_N)

            区間偏差重量 = (
                区間偏差重量
                * (0.95 + 0.10 * 馬別乱数_u)
                * (0.96 + 0.08 * 区間別乱数_v)
            )

            区間別着順 = pd.Series(区間偏差重量).rank(ascending=False, method="first").to_numpy()
            for idx in range(出走数_N):
                区間別着順_list[idx].append(int(区間別着順[idx]))

        df["区間別着順"] = 区間別着順_list

        # 最終区間の偏差重量をゴールタイムへ変換
        最終結果偏重 = 区間偏差重量
        基準タイム = df["予測平均タイム"].to_numpy(dtype=float)
        基準タイム標準偏差 = df["予測タイム標準偏差"].to_numpy(dtype=float)

        最終結果偏重_std = float(np.std(最終結果偏重))
        if 最終結果偏重_std == 0.0:
            最終結果偏差値 = np.full(出走数_N, 50.0)
        else:
            最終結果偏差値 = 50.0 + 10.0 * (最終結果偏重 - np.mean(最終結果偏重)) / 最終結果偏重_std

        # 偏差値係数(10.0)と分母を一致させる
        標準化差分_np = (最終結果偏差値 - 50.0) / 10.0
        補正済差分_np = np.where(
            標準化差分_np >= 0.0,
            np.maximum(0.0, 1.0 + 標準化差分_np) ** self.設定.上位タイム圧縮乗数 - 1.0,
            標準化差分_np * self.設定.下位タイム拡大掛け目,
        )

        df["予測タイム"] = (
            基準タイム * 全体ペース係数 - 補正済差分_np * 基準タイム標準偏差
        ).round(3)

        df["予想着順"] = df["予測タイム"].rank(method="min").astype(int)

        # 予想着順で並べ替えたあと、1つ上の行とのタイム差から着差表記を生成
        df = df.sort_values("予想着順").reset_index(drop=True)
        タイム差 = df["予測タイム"].diff().fillna(0.0)
        df["着差"] = タイム差.apply(レース統計計算機.calc_着差表記)
        df["予測タイム"] = df["予測タイム"].round(2)

        return 第3段階最終出力規格.from_df(df)


# ===================================
# 実行部分
if __name__ == "__main__":
    設定 = レース再現設定()
    予測器_obj = レース予測器()
    再現器_obj = レース再現器(設定)

    new_df = pd.read_csv("再現予測用.csv")
    技能値_df = pd.read_csv("馬技能値.csv")

    対象レースID = 1
    レース_spec = レース入力規格.from_df(new_df[new_df["レースID"] == 対象レースID])
    技能値_spec = 技能値入力規格.from_df(技能値_df[技能値_df["レースID"] == 対象レースID])

    第1段階_spec = merge_馬技能値(レース_spec, 技能値_spec)
    基本_spec, 区間_spec = 予測器_obj.予測実行(第1段階_spec)
    結果_spec = 再現器_obj.レース再現実行(基本_spec, 区間_spec)

    print(結果_spec.to_df().to_string(index=False))
