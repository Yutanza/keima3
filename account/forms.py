from django import forms


class 登録者SignupForm(forms.Form):
    名前 = forms.CharField(max_length=100, label="名前（馬主名・表示名）")

    def signup(self, request, user):
        user.名前 = self.cleaned_data["名前"]
        user.save(update_fields=["名前"])
