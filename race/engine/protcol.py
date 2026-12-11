from dataclasses import dataclass, field, fields
from typing import Any, Self
from typing import get_type_hints 
import pandas as pd


class 受渡規格:
    """1レース分のテーブル資実を列ごとのlistとして保持する純粋な器"""

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        for name in cls.__dict__.get("__annotations__",{}).keys():
            if name not in cls.__dict__.keys():
                setattr(cls, name, field(default_factory=list))
        dataclass(cls)

    @classmethod
    def cols(cls) -> list[str]:
        """規格が定義する全列名のリストを返す"""
        return [f.name for f in fields(cls)]

    def to_df(self) -> pd.DataFrame:
        """保持しているlist群をそのままDataFrameへ展開する"""
        return pd.DataFrame({f.name: getattr(self, f.name) for f in fields(self)})

    @classmethod
    def from_df(cls, df: pd.DataFrame) -> Self:
        """DataFrameから自規格の列だけを抜き出して実体化する"""
        return cls(**{col: df[col].tolist() for col in cls.cols()})



# --- 入口の規格 ---
class レース入力規格(受渡規格):
    レースID: list[int]
    馬番: list[int]
    レース種別: list[int]
    距離: list[int]
    枠: list[int]
    年齢: list[int]
    性別: list[int]
    馬体重差: list[float]
    斤量差: list[float]
    天気: list[int]
    馬場: list[int]
    周回方向: list[int]
    コーナー数: list[int]


class 技能値入力規格(受渡規格):
    レースID: list[int]
    馬番: list[int]
    スピード: list[float]
    持久力: list[float]
    勝負根性: list[float]
    出走前曲線係数_序盤: list[float]
    出走前曲線係数_中盤: list[float]
    出走前曲線係数_終盤: list[float]


# --- 第1段階出口（継承で13列＋6列＝19列を自動統合） ---
class 第1段階出口規格(レース入力規格):
    スピード: list[float]
    持久力: list[float]
    勝負根性: list[float]
    出走前曲線係数_序盤: list[float]
    出走前曲線係数_中盤: list[float]
    出走前曲線係数_終盤: list[float]


# --- 第2段階出口（継承でさらに推論結果を積み増し） ---
class 第2段階基本出口規格(第1段階出口規格):
    期待実力値: list[float]
    # 脚質: list[int]
    逃げ馬頭数: list[int]
    先行馬割合: list[float]
    内枠逃げ馬数: list[int]
    予測平均タイム: list[float]
    予測タイム標準偏差: list[float]
    期待実力予測: list[float]


class 第2段階区間出口規格(第2段階基本出口規格):
    馬識別_Idx: list[int]
    区間番号: list[int]
    レース進行度: list[float]
    結果実力予測: list[float]


# --- 第3段階出口（継承を断ち切り、お役御免の17列を捨てて純化） ---
class 第3段階最終出力規格(受渡規格):
    レースID: list[int]
    馬番: list[int]
    レース種別: list[int]
    距離: list[int]
    枠: list[int]
    期待実力値: list[float]
    AIオッズ: list[float]
    区間別着順: list[list[int]]
    予測タイム: list[float]
    着差: list[str]
    予想着順: list[int]
    # 脚質: list[int]
