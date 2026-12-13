import itertools
from django.db import transaction

from account.models import 登録者
from baken.models import 馬券購入
from race.models import レース, レースTb
from race.engine.protcol import 受渡規格

# baken/views.py の 券種定義_LIST と表記・番号を完全一致させる
券種_単勝 = 1
券種_複勝 = 2
券種_枠連 = 3
券種_馬連 = 4
券種_ワイド = 5
券種_馬単 = 6
券種_3連複 = 7
券種_3連単 = 8


class 買支入力規格(受渡規格):
    レースID: list[str]
    馬番: list[int]
    枠番: list[int]
    AIオッズ: list[float]


class 買支出力規格(受渡規格):
    レースID: list[str]
    馬番組合せ: list[list[int]]
    AI購入額: list[int]
    券種: int = 0


def get_買支登録者() -> 登録者:
    """システム用の買支アカウントを取得・生成する"""
    obj, _ = 登録者.objects.get_or_create(id=9999, defaults={"名前": "AIマーケットメイカー"})
    return obj


def extract_上位5頭(入力_spec: 買支入力規格) -> tuple[list[int], list[int]]:
    """AIオッズの昇順で上位5頭の (馬番_list, 枠番_list) を抽出する"""
    上位_list = sorted(
        zip(入力_spec.馬番, 入力_spec.枠番, 入力_spec.AIオッズ),
        key=lambda x: x[2],
    )[:5]
    return [u for u, _, _ in 上位_list], [w for _, w, _ in 上位_list]


def calc_単勝買支(入力_spec: 買支入力規格, 購入総額: int = 14000) -> 買支出力規格:
    上位馬番_list, _ = extract_上位5頭(入力_spec)
    買い目_list = [[u] for u in 上位馬番_list]
    単価_int = (購入総額 // len(買い目_list) // 100) * 100
    return 買支出力規格(
        レースID=[入力_spec.レースID[0]] * len(買い目_list),
        馬番組合せ=買い目_list,
        AI購入額=[単価_int] * len(買い目_list),
        券種=券種_単勝,
    )


def calc_複勝買支(入力_spec: 買支入力規格, 購入総額: int = 14000) -> 買支出力規格:
    上位馬番_list, _ = extract_上位5頭(入力_spec)
    買い目_list = [[u] for u in 上位馬番_list]
    単価_int = (購入総額 // len(買い目_list) // 100) * 100
    return 買支出力規格(
        レースID=[入力_spec.レースID[0]] * len(買い目_list),
        馬番組合せ=買い目_list,
        AI購入額=[単価_int] * len(買い目_list),
        券種=券種_複勝,
    )


def calc_枠連買支(入力_spec: 買支入力規格, 購入総額: int = 12000) -> 買支出力規格:
    _, 上位枠番_list = extract_上位5頭(入力_spec)
    買い目_list = [list(c) for c in sorted({tuple(sorted(c)) for c in itertools.combinations(上位枠番_list, 2)})]
    単価_int = (購入総額 // len(買い目_list) // 100) * 100
    return 買支出力規格(
        レースID=[入力_spec.レースID[0]] * len(買い目_list),
        馬番組合せ=買い目_list,
        AI購入額=[単価_int] * len(買い目_list),
        券種=券種_枠連,
    )


def calc_馬連買支(入力_spec: 買支入力規格, 購入総額: int = 12000) -> 買支出力規格:
    上位馬番_list, _ = extract_上位5頭(入力_spec)
    買い目_list = [list(c) for c in itertools.combinations(sorted(上位馬番_list), 2)]
    単価_int = (購入総額 // len(買い目_list) // 100) * 100
    return 買支出力規格(
        レースID=[入力_spec.レースID[0]] * len(買い目_list),
        馬番組合せ=買い目_list,
        AI購入額=[単価_int] * len(買い目_list),
        券種=券種_馬連,
    )


def calc_ワイド買支(入力_spec: 買支入力規格, 購入総額: int = 12000) -> 買支出力規格:
    上位馬番_list, _ = extract_上位5頭(入力_spec)
    買い目_list = [list(c) for c in itertools.combinations(sorted(上位馬番_list), 2)]
    単価_int = (購入総額 // len(買い目_list) // 100) * 100
    return 買支出力規格(
        レースID=[入力_spec.レースID[0]] * len(買い目_list),
        馬番組合せ=買い目_list,
        AI購入額=[単価_int] * len(買い目_list),
        券種=券種_ワイド,
    )


def calc_馬単買支(入力_spec: 買支入力規格, 購入総額: int = 12000) -> 買支出力規格:
    上位馬番_list, _ = extract_上位5頭(入力_spec)
    買い目_list = [list(p) for p in itertools.permutations(上位馬番_list, 2)]
    単価_int = (購入総額 // len(買い目_list) // 100) * 100
    return 買支出力規格(
        レースID=[入力_spec.レースID[0]] * len(買い目_list),
        馬番組合せ=買い目_list,
        AI購入額=[単価_int] * len(買い目_list),
        券種=券種_馬単,
    )


def calc_3連複買支(入力_spec: 買支入力規格, 購入総額: int = 12000) -> 買支出力規格:
    上位馬番_list, _ = extract_上位5頭(入力_spec)
    買い目_list = [list(c) for c in itertools.combinations(sorted(上位馬番_list), 3)]
    単価_int = (購入総額 // len(買い目_list) // 100) * 100
    return 買支出力規格(
        レースID=[入力_spec.レースID[0]] * len(買い目_list),
        馬番組合せ=買い目_list,
        AI購入額=[単価_int] * len(買い目_list),
        券種=券種_3連複,
    )


def calc_3連単買支(入力_spec: 買支入力規格, 購入総額: int = 12000) -> 買支出力規格:
    上位馬番_list, _ = extract_上位5頭(入力_spec)
    買い目_list = [list(p) for p in itertools.permutations(上位馬番_list, 3)]
    単価_int = (購入総額 // len(買い目_list) // 100) * 100
    return 買支出力規格(
        レースID=[入力_spec.レースID[0]] * len(買い目_list),
        馬番組合せ=買い目_list,
        AI購入額=[単価_int] * len(買い目_list),
        券種=券種_3連単,
    )


買支計算設定_dict = {
    券種_単勝: (calc_単勝買支, 14000),
    券種_複勝: (calc_複勝買支, 14000),
    券種_枠連: (calc_枠連買支, 12000),
    券種_馬連: (calc_馬連買支, 12000),
    券種_ワイド: (calc_ワイド買支, 12000),
    券種_馬単: (calc_馬単買支, 12000),
    券種_3連複: (calc_3連複買支, 12000),
    券種_3連単: (calc_3連単買支, 12000),
}


@transaction.atomic
def 買支実行(レース_id_str: str) -> None:
    """指定レースの全8券種買支馬券を 馬券購入 へ一括登録する"""
    race = レース.objects.get(レースID=レース_id_str)
    出走_list = list(レースTb.objects.filter(レース=race).order_by("馬番"))
    買支登録者 = get_買支登録者()

    入力_spec = 買支入力規格(
        レースID=[レース_id_str] * len(出走_list),
        馬番=[e.馬番 for e in 出走_list],
        枠番=[e.枠 for e in 出走_list],
        AIオッズ=[float(e.AIオッズ or 999.9) for e in 出走_list],
    )

    新規馬券_list: list[馬券購入] = []
    for 計算関数, 購入総額 in 買支計算設定_dict.values():
        出力_spec = 計算関数(入力_spec, 購入総額=購入総額)
        for 買い目_list, 購入額 in zip(出力_spec.馬番組合せ, 出力_spec.AI購入額):
            新規馬券_list.append(
                馬券購入(
                    購入者=買支登録者,
                    レース=race,
                    券種=出力_spec.券種,
                    買い目=買い目_list,
                    購入額=購入額,
                )
            )
    馬券購入.objects.bulk_create(新規馬券_list)
