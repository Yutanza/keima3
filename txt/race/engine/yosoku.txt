from dataclasses import dataclass
from pathlib import Path
import numpy as np

import joblib
import pandas as pd

from keima3.settings import MODEL_DIR

# プロジェクトルート（keima直下）を探索経路へ追加し、どこから実行してもDjangoを初期化可能にする



@dataclass(frozen=True)
class 予測設定項目規格:
    X_予測用列項目: list[str]
    保存pkl_path:Path


予測設定項目 = {
    "期待実力": 予測設定項目規格(
        X_予測用列項目=[
            "レース種別", "距離", "枠", "年齢", "性別", "馬体重差", "斤量差",
            "天気", "馬場", "周回方向", "コーナー数", 
            # "脚質",
            "出走前曲線係数_序盤", "出走前曲線係数_中盤", "出走前曲線係数_終盤",
        ],
        保存pkl_path=MODEL_DIR.joinpath("期待実力予測モデル.pkl")
    ),
    "結果実力": 予測設定項目規格(
        X_予測用列項目=[
            "レース種別", "距離", "枠", "年齢", "性別", "馬体重差", "斤量差",
            "天気", "馬場", "周回方向", "コーナー数", "区間番号", "レース進行度",
            # "脚質", 
            "逃げ馬頭数", "先行馬割合", "内枠逃げ馬数", "期待実力値",
            "出走前曲線係数_序盤", "出走前曲線係数_中盤", "出走前曲線係数_終盤",
        ],
        保存pkl_path=MODEL_DIR.joinpath("結果実力予測モデル.pkl")
    ),
    "タイム平均": 予測設定項目規格(
        X_予測用列項目=[
            "レース種別", "距離", "天気", "馬場", "周回方向", "コーナー数",
        ],
        保存pkl_path=MODEL_DIR.joinpath("タイム平均予測モデル.pkl")
    ),
    "タイム標準偏差": 予測設定項目規格(
        X_予測用列項目=[
            "レース種別", "距離", "天気", "馬場", "周回方向", "コーナー数",
        ],
        保存pkl_path=MODEL_DIR.joinpath("タイム標準偏差予測モデル.pkl")
    ),
}

    
class 予測設定:
    def __init__(self,予測名: str):
        if 予測名 not in 予測設定項目.keys():
            raise ValueError(f"有効な予測名を指定してください: {list(予測設定項目.keys())}")
        self.予測設定項目= 予測設定項目[予測名]
        self.予測名 = 予測名
        


#文字列で、予測名を入れてね♡
class 予測器:
    def __init__(self,予測名:str):
        self.設定=予測設定(予測名)
        self.model=joblib.load(self.設定.予測設定項目.保存pkl_path)

    def 予測実行(self,対象df:pd.DataFrame)->np.ndarray:
        X_列項目=self.設定.予測設定項目.X_予測用列項目
        if not set(対象df.columns)>=set(X_列項目):
            raise ValueError("予測のための列項目が足りません")
        
        入力_df=対象df[X_列項目]
        結果_arry=self.model.predict(入力_df)

        return 結果_arry


    



