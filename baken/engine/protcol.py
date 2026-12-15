from dataclasses import dataclass, field, fields
import itertools
from typing import Any, Self
import pandas as pd

from baken.models import 馬券購入履歴 as bk

# 券種コード: (選択頭数, 着順指定の有無)
券種ルール_dict: dict[int, tuple[int, bool]] = {
    bk.券種選択肢.単勝: (1, True),
    bk.券種選択肢.複勝: (1, False),
    bk.券種選択肢.枠連: (2, False),
    bk.券種選択肢.馬連: (2, False),
    bk.券種選択肢.ワイド: (2, False),
    bk.券種選択肢.馬単: (2, True),
    bk.券種選択肢.三連複: (3, False),
    bk.券種選択肢.三連単: (3, True),
}


class 買支規格:
    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        for name in cls.__dict__.get("__annotations__", {}).keys():
            if name not in cls.__dict__.keys():
                setattr(cls, name, field(default_factory=list))
        dataclass(cls)

    @classmethod
    def cols(cls) -> list[str]:
        return [f.name for f in fields(cls)]

    def to_df(self) -> pd.DataFrame:
        return pd.DataFrame({f.name: getattr(self, f.name) for f in fields(self)})

    @classmethod
    def from_df(cls, df: pd.DataFrame) -> Self:
        return cls(**{col: df[col].tolist() for col in cls.cols()})


class 買支入力規格(買支規格):
    レースID: list[str]
    馬番: list[int]
    枠番: list[int]
    AIオッズ: list[float]


class 買支出力規格(買支規格):
    レースID: list[str]
    馬番組合せ: list[list[int]]
    AI購入額: list[int]
    券種: int = 0
    全馬券一円購入総額: int = 0


@dataclass
class 買目規格:
    """馬券の選択内容と展開操作を共通化する基底規格"""

    券種: int = bk.券種選択肢.単勝
    方式: str = bk.方式選択肢.通常
    選択番号: list[list[int]] = field(default_factory=list)
    単価: int = 100

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)
        for name in cls.__dict__.get("__annotations__", {}).keys():
            if name not in cls.__dict__:
                setattr(cls, name, field(default_factory=list))
        dataclass(cls)

    def 原子馬券買目_list(self) -> list[list[int]]:
        """券種・方式・選択番号から重複のない原子買い目（馬番/枠番配列のリスト）を展開する"""
        選択数, 着順指定 = 券種ルール_dict[self.券種]

        if self.方式 == bk.方式選択肢.通常:
            return [[n] for n in sorted(set(self.選択番号[0]))]

        if self.方式 == bk.方式選択肢.ボックス:
            対象_list = self.選択番号[0]
            組合せ_iter = (
                itertools.permutations(range(len(対象_list)), 選択数)
                if 着順指定
                else itertools.combinations(range(len(対象_list)), 選択数)
            )
            正規化_set = {
                tuple(対象_list[i] for i in idxs)
                if 着順指定
                else tuple(sorted(対象_list[i] for i in idxs))
                for idxs in 組合せ_iter
            }
            return [list(c) for c in sorted(正規化_set)]

        # formation / nagashi を共通の列直積へ正規化
        対象列_list = (
            [self.選択番号[0]] + [self.選択番号[1]] * (選択数 - 1)
            if self.方式 == bk.方式選択肢.ながし
            else self.選択番号
        )
        同番号許容 = self.券種 == bk.券種選択肢.枠連
        正規化_set = {
            組合せ if 着順指定 else tuple(sorted(組合せ))
            for 組合せ in itertools.product(*対象列_list)
            if 同番号許容 or len(set(組合せ)) == 選択数
        }
        return [list(c) for c in sorted(正規化_set)]


class 馬券購入規格(買目規格):
    """1投票（1券種・1方式）分の購入要求を運ぶ規格"""

    購入者_id: int = 0
    レースID: str = ""


class 払戻問合規格(買目規格):
    """現在の票計に基づく払戻額・倍率の問い合わせを運ぶ規格"""

    レースID: str = ""
