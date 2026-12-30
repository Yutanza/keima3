from dataclasses import dataclass,field
from account.models import 登録者
from race.models import レース, 馬
import random
from datetime import datetime


@dataclass
class 開催規格:
    """① レース開催用の『器』を用意するための規格"""
    # --- 1. 必須項目（初期値なし）を先に並べる ---
    開催年: int
    開催月: int
    開催日: int
    競馬場ID: レース.競馬場選択肢  # str のサブクラスなので文字列もそのまま渡せる
    開催五分枠: int               # 0〜287
    開催者: 登録者
    

    # --- 2. 任意項目（初期値あり）を後ろに並べる ---
    レースID: str = field(init=False)
    開催予定日時:datetime=field(init=False)
    レース名: str | None = None
    レース種別: int = レース.レース種別選択肢.芝
    馬場: int =field(init=False)
    天気: int = レース.天気選択肢.晴
    周回方向: int = レース.周回方向選択肢.右
    距離: int=2000
    コーナー数: int | None = None
    出走数: int = 16
    一着賞金: int = レース.設定一着賞金
    二着賞金: int = レース.設定二着賞金
    三着賞金: int = レース.設定三着賞金
    四着賞金: int = レース.設定四着賞金
    五着賞金: int = レース.設定五着賞金
    開催費: int = レース.設定開催費

    def __post_init__(self) -> None:
        # 日付妥当性と五分枠（0〜287）の検証を兼ねる
        self.開催予定日時=self._開催予定日時()
        self.レースID = self._開催レースID()
        self.レース名=self._開催レース名()
        self.コーナー数=self._開催コーナー数()
        self.馬場=self._開催馬場()


    def _開催レースID(self) -> str:
        return f"{self.開催年:04d}{self.開催月:02d}{self.開催日:02d}{self.競馬場ID}{self.開催五分枠:03d}"

    def _開催予定日時(self) -> datetime:
        時, 分 = divmod(self.開催五分枠 * 5, 60)
        return datetime(self.開催年, self.開催月, self.開催日, 時, 分)

    def _開催レース名(self) -> str:
        if self.レース名 and self.レース名.strip():
            return self.レース名.strip()
        return  f"KRA特別_{self.レースID[-3:]}"

    def _開催コーナー数(self) -> int:
        if self.コーナー数 is not None:
            return self.コーナー数
        if self.周回方向 == レース.周回方向選択肢.直線:
            return 0
        return 2 if self.距離 < 1600 else 4

    def _開催馬場(self)->int:
        if self.天気 in [レース.天気選択肢.晴,レース.天気選択肢.曇]:
                馬場候補=[レース.馬場選択肢.良,レース.馬場選択肢.稍重]
        else:
            馬場候補=[レース.馬場選択肢.稍重,レース.馬場選択肢.重,レース.馬場選択肢.不良]
        return random.choice(馬場候補)

    def to_model(self) -> dict:
        """モデル保存用のデータ辞書を返す（変換元の4項目とlookup用のレースIDを除外）"""
        return {
            "レース名": self.レース名,
            "レース種別": self.レース種別,
            "距離": self.距離,
            "馬場": self.馬場,
            "天気": self.天気,
            "周回方向": self.周回方向,
            "コーナー数": self.コーナー数,
            "出走数": self.出走数,
            "競馬場ID": self.競馬場ID,
            "一着賞金": self.一着賞金,
            "二着賞金": self.二着賞金,
            "三着賞金": self.三着賞金,
            "四着賞金": self.四着賞金,
            "五着賞金": self.五着賞金,
            "開催予定日時": self.開催予定日時,
            "開催者": self.開催者,
        }


@dataclass
class 出走規格:
    """② 指定レースの『レースTb』へ登録する馬群を運ぶ規格"""
    レース: レース
    登録馬_list: list[馬]
    is_自動出走: bool = False
    

    def calc_枠番_list(self) -> list[int]:
        """出走頭数に応じたJRA準拠の枠番リスト（1〜8枠）を返す"""
        出走数=self.レース.出走数
        if 出走数 <= 8:
            return list(range(1, 出走数 + 1))

        counts = [1] * 8
        extra = 出走数 - 8
        while extra > 0:
            for i in range(7, -1, -1):
                if extra <= 0:
                    break
                counts[i] += 1
                extra -= 1

        枠番_list: list[int] = []
        for 枠番, cnt in enumerate(counts, start=1):
            枠番_list.extend([枠番] * cnt)
        return 枠番_list
