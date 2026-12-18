from datetime import date
from django import forms
from race.models import レース


class レース枠検索Form(forms.Form):
    """開催年・開催月・開催日・競馬場を選ぶ検索バー用フォーム"""

    開催年 = forms.TypedChoiceField(coerce=int, label="開催年")
    開催月 = forms.TypedChoiceField(
        choices=[(m, f"{m}月") for m in range(1, 13)],
        coerce=int,
        label="開催月",
    )
    開催日 = forms.TypedChoiceField(
        choices=[(d, f"{d}日") for d in range(1, 32)],
        coerce=int,
        label="開催日",
    )
    競馬場ID = forms.ChoiceField(
        choices=レース.競馬場選択肢.choices,
        label="競馬場",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        current_year = date.today().year
        self.fields["開催年"].choices = [
            (y, f"{y}年") for y in range(current_year, current_year + 3)
        ]

    def clean(self):
        cleaned = super().clean()
        year = cleaned.get("開催年")
        month = cleaned.get("開催月")
        day = cleaned.get("開催日")
        if year and month and day:
            try:
                date(year, month, day)
            except ValueError:
                raise forms.ValidationError("存在しない日付が指定されています。")
        return cleaned


class 私催レース編集Form(forms.Form):
    """私催作成.編集可索引名（11項目）と一致させた予約フォーム"""

    レース名 = forms.CharField(
        max_length=100,
        required=False,
        label="レース名（空欄で自動命名）",
    )
    レース種別 = forms.TypedChoiceField(
        choices=レース.レース種別選択肢.choices,
        coerce=int,
    )
    距離 = forms.IntegerField(min_value=800, max_value=4000)
    天気 = forms.TypedChoiceField(
        choices=レース.天気選択肢.choices,
        coerce=int,
    )
    周回方向 = forms.TypedChoiceField(
        choices=レース.周回方向選択肢.choices,
        coerce=int,
    )
    出走数 = forms.IntegerField(min_value=2, max_value=18)

    一着賞金 = forms.IntegerField(min_value=レース.設定一着賞金)
    二着賞金 = forms.IntegerField(min_value=レース.設定二着賞金)
    三着賞金 = forms.IntegerField(min_value=レース.設定三着賞金)
    四着賞金 = forms.IntegerField(min_value=レース.設定四着賞金)
    五着賞金 = forms.IntegerField(min_value=レース.設定五着賞金)
