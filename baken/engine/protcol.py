from dataclasses import dataclass, field, fields
import pandas as pd
from typing import Any, Self
import itertools
import math
from django.db import transaction

from account.models import 登録者
from baken.models import 馬券購入
from race.models import レース, レースTb


class 買目規格:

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


class 買支入力規格(買目規格):
    レースID: list[str]
    馬番: list[int]
    枠番: list[int]
    AIオッズ: list[float]


class 買支出力規格(買目規格):
    レースID: list[str]
    馬番組合せ: list[list[int]]
    AI購入額: list[int]
    券種: int = 0
    全馬券一円購入総額: int = 0




class 馬券購入規格(買目規格):
    """1投票（1券種・1方式）分の購入要求を運ぶ規格"""

    購入者_id: int = 0 
    レースID: str = ""
    券種: int = 0
    方式: str = "single"          # "single" | "formation" | "nagashi" | "box"
    選択番号: list[list[int]]     # 列ごとの番号配列（例: box [[1, 2, 3]] / nagashi [[1], [2, 3]]）
    単価: int = 100


# （以下、券種定数・_上位5頭抽出・calc_*買支計算・買支実行 はそのまま配置）
