import random

from django.db import transaction
from account.models import 登録者
from baken.engine.kaisasae import 買支実行
from race.engine.race_run import レース事前予測保存
from race.models import レース, レースTb, 馬
from race.syussou_junbi.protcol import 開催規格, 出走規格
from bank.trade import 引落操作

from dataclasses import replace


def レース開催登録(spec: 開催規格) -> tuple[レース, bool]:
    """① 開催規格をもとに『出走募集中』のレースを取得または新規作成する"""
    return レース.objects.get_or_create(
        レースID=spec.レースID,
        defaults=spec.to_model(),
    )


class error_出走上限超過(Exception):
    """同一日の手動出走上限（3走）を超過した例外"""


@transaction.atomic
def 出走登録(spec: 出走規格) -> None:
    """② 出走規格の内容をそのままレースTbへ保存する登録操作"""
    race = spec.レース

    if not spec.is_自動出走:
        開催日_str = race.レースID[:8]
        for horse in spec.登録馬_list:
            当日出走数 = レースTb.objects.filter(
                馬=horse,
                レース__レースID__startswith=開催日_str,
                is_自動出走=False,
            ).count()
            if 当日出走数 >= 3:
                raise error_出走上限超過(
                    f"{horse.馬名} は当日すでに{当日出走数}走登録済みのため出走できません"
                )

    既存数 = レースTb.objects.filter(レース=race).count()

    明細_list: list[レースTb] = []
    for offset, horse in enumerate(spec.登録馬_list, start=1):
        体重 = horse.馬体重 if horse.馬体重 is not None else (
            455.0 if horse.性別 == 馬.性別選択肢.牝 else 480.0
        )
        斤量 = 54.0 if horse.性別 == 馬.性別選択肢.牝 else 56.0
        明細_list.append(
            レースTb(
                レース=race,
                馬=horse,
                枠=0,
                馬番=既存数 + offset,
                馬体重=体重,
                斤量=斤量,
                is_自動出走=spec.is_自動出走,
            )
        )

    if 明細_list:
        レースTb.objects.bulk_create(明細_list)


@transaction.atomic
def 出走確定(レースID: str) -> レース:
    """出走締切時に不足枠を補充して出走登録し、枠番・事前予測・状態を『確定』にする"""
    race = レース.objects.select_for_update().get(レースID=レースID)
    既登録馬id_list = list(
        レースTb.objects.filter(レース=race).values_list("馬_id", flat=True)
    )

    # 1. 定員に満たない場合はKRA所属馬から不足分を抽出して出走登録()へ渡す
    不足数 = race.出走数 - len(既登録馬id_list)
    if 不足数 > 0:
        候補馬_list = list(
            馬.objects.filter(KRA所属区分=馬.所属区分選択肢.KRA所属).exclude(
                馬_id__in=既登録馬id_list
            )
        )
        補充馬_list = random.sample(候補馬_list, 不足数)
        出走登録(出走規格(レース=race, 登録馬_list=補充馬_list, is_自動出走=True))

    # 2. 全出走馬に枠番・馬番・体重差・斤量差を確定付与
    全出走_list = list(レースTb.objects.filter(レース=race).order_by("id"))
    全出走_pcl=出走規格(race,[e.馬 for e in 全出走_list])
    枠番_list =全出走_pcl.calc_枠番_list()
    体重平均 = sum(e.馬体重 for e in 全出走_list) / race.出走数
    斤量平均 = sum(e.斤量 for e in 全出走_list) / race.出走数

    for idx, entry in enumerate(全出走_list):
        entry.枠 = 枠番_list[idx]
        entry.馬番 = idx + 1
        entry.馬体重差 = round(entry.馬体重 - 体重平均, 2)
        entry.斤量差 = round(entry.斤量 - 斤量平均, 2)

    レースTb.objects.bulk_update(全出走_list, ["枠", "馬番", "馬体重差", "斤量差"])

    # 3. 事前予測（AIオッズ算出）を実行し、レース状態を「確定」へ更新
    レース事前予測保存(race.レースID)
    買支実行(race.レースID)
    race.状態 = レース.状態選択肢.投票受付中
    race.save(update_fields=["状態"])
    
    return race




芝距離候補_list: list[int] = [1000, 1200, 1400, 1600, 1800, 2000, 2200, 2400, 2600, 3000, 3200, 3400, 3600]
ダート距離候補_list: list[int] = [1000, 1200, 1400, 1600, 1800, 2000, 2400, 2600]


def _select_天気(開催月: int) -> int:
    """開催月に応じた確率重みで天気選択肢（int）を乱数選択する"""
    if 3 <= 開催月 <= 11:
        # 晴:曇:雨 = 5:2:2、残り1を雪(5)以外のその他（小雨・小雪）で均等分配
        候補_list = [
            レース.天気選択肢.晴,
            レース.天気選択肢.曇,
            レース.天気選択肢.雨,
            レース.天気選択肢.小雨,
        ]
        重み_list = [50, 20, 20,10]
    else:
        # 晴:曇:雨 = 5:2:2、残り1をその他（小雨・小雪・雪）で均等分配
        候補_list = [
            レース.天気選択肢.晴,
            レース.天気選択肢.曇,
            レース.天気選択肢.雨,
            レース.天気選択肢.小雨,
            レース.天気選択肢.小雪,
            レース.天気選択肢.雪,
        ]
        重み_list = [15, 6, 6, 1, 1, 1]

    return random.choices(候補_list, weights=重み_list, k=1)[0]




@transaction.atomic
def 公催登録(開催年: int, 開催月: int, 開催日: int) -> list[レース]:
    """1. 指定日の公催24レース（統一条件・各15頭＝計360走）を一括編成・確定する"""
    kra_owner, _ = 登録者.objects.get_or_create(id=0, defaults={"username":"kra_official","名前": "KRA公式"})

    # その日の全24レースで統一する条件を決定
    出走数 = 15
    競馬場番号 = ((開催月 + 開催日) % len(レース.競馬場選択肢.choices)) + 1
    競馬場ID = レース.競馬場選択肢(f"{競馬場番号:02d}")
    周回方向 = (開催日 % 2) 
    天気 = _select_天気(開催月)

    レース種別 = random.choices(
        [レース.レース種別選択肢.芝, レース.レース種別選択肢.ダート],
        weights=[7, 3],
        k=1,
    )[0]
    距離 = random.choice(
        芝距離候補_list if レース種別 == レース.レース種別選択肢.芝 else ダート距離候補_list
    )

    # KRA所属馬360頭をシャッフルし、15頭ずつ24レース分へ重複なく分割
    所属全頭_list = list(馬.objects.filter(KRA所属区分=馬.所属区分選択肢.KRA所属))
    random.shuffle(所属全頭_list)

    確定レース_list: list[レース] = []
    for hour in range(24):
        # 1時間おき＝5分枠12コマ刻み（000, 012, ..., 276）
        spec = 開催規格(
            開催年=開催年,
            開催月=開催月,
            開催日=開催日,
            競馬場ID=競馬場ID,
            開催五分枠=hour * 12,
            開催者=kra_owner,
            距離=距離,
            レース名=f"KRA公催 第{hour + 1}R",
            レース種別=レース種別,
            天気=天気,
            周回方向=周回方向,
            出走数=出走数,
            一着賞金=30000,
            二着賞金=15000,
            三着賞金=9000,
            四着賞金=3000,
            五着賞金=3000,
            開催費=0,
        )
                    
        race, didCreate = レース開催登録(spec)
        if not didCreate:
            確定レース_list.append(race)
            continue
        出走馬_list = 所属全頭_list[hour * 出走数 : (hour + 1) * 出走数]
        出走登録(出走規格(レース=race, 登録馬_list=出走馬_list, is_自動出走=True))
        確定レース_list.append(出走確定(race.レースID))

    return 確定レース_list





# ファイル先頭の読込部分へ追記

規定開催費=20000

def 開催引落(race: レース) -> None:
    """私催レース作成時に1〜5着の賞金合計を開催者の口座から引き落とす"""
    賞金合計_int = (
        race.一着賞金
        + race.二着賞金
        + race.三着賞金
        + race.四着賞金
        + race.五着賞金
    )
    引落額 = 賞金合計_int + race.開催費
    引落操作(引落額, race.開催者)


class 私催作成:
    編集可索引名=["レース名","レース種別","距離","天気","周回方向","出走数","一着賞金","二着賞金","三着賞金","四着賞金","五着賞金"]
    def __init__(self,開催年:int,開催月:int,開催日:int,開催五分枠:int,開催者:登録者,競馬場ID:レース.競馬場選択肢):
        self.規格=開催規格(
            開催年=開催年,
            開催月=開催月,
            開催日=開催日,
            開催五分枠=開催五分枠,
            開催者=開催者,
            競馬場ID=競馬場ID
        )
        self.全索引_dict=self.規格.to_model()

    def 私催予約用_dict(self)->dict:
        編集可_dict={k:self.全索引_dict[k] for k in self.編集可索引名}
        return 編集可_dict
    
    @transaction.atomic
    def 私催登録(self,編集済_dict:dict)->tuple[レース, bool]:
        編集用_dict={k:編集済_dict[k] for k in self.編集可索引名}
        self.規格=replace(self.規格,コーナー数=None,**編集用_dict)
        race,didCreate=レース開催登録(self.規格)
        if didCreate:
            開催引落(race)
            pass

        return race,didCreate


def 私催出走登録(レースID: str, 登録馬: 馬) -> None:
    """3. 出走募集中の私催レースへ1頭ずつ出走登録する"""
    race = レース.objects.get(レースID=レースID)
    出走登録(出走規格(レース=race, 登録馬_list=[登録馬], is_自動出走=False))
