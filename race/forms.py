from datetime import datetime
from django import forms
from race.models import レース


def _generate_next_race_id() -> str:
    """当日日付（8桁）+ 場コード01（2桁）+ 連番（3桁）の13桁IDを生成する"""
    prefix = f"{datetime.now().strftime('%Y%m%d')}01"
    latest = (
        レース.objects.filter(レースID__startswith=prefix)
        .order_by("-レースID")
        .first()
    )
    if latest and latest.レースID[-3:].isdigit():
        next_seq = int(latest.レースID[-3:]) + 1
    else:
        next_seq = 1
    return f"{prefix}{next_seq:03d}"


class レース開催Form(forms.ModelForm):
    コーナー数 = forms.IntegerField(
        required=False,
        min_value=0,
        max_value=8,
        label="コーナー数（空欄で自動設定）",
    )

    class Meta:
        model = レース
        fields = [
            "レースID",
            "レース名",
            "レース種別",
            "距離",
            "馬場",
            "天気",
            "周回方向",
            "コーナー数",
            "出走数",
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            self.initial.setdefault("レースID", _generate_next_race_id())
            self.initial.setdefault("レース種別", レース.レース種別選択肢.芝)
            self.initial.setdefault("距離", 2000)
            self.initial.setdefault("馬場", レース.馬場選択肢.良)
            self.initial.setdefault("天気", レース.天気選択肢.晴)
            self.initial.setdefault("周回方向", レース.周回方向選択肢.右)
            self.initial.setdefault("出走数", 16)

    def clean_レースID(self) -> str:
        race_id = self.cleaned_data["レースID"].strip()
        if not race_id.isdigit() or len(race_id) != 13:
            raise forms.ValidationError("レースIDは13桁の半角数字で入力してください。")
        return race_id
