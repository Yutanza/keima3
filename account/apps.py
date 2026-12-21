from django.apps import AppConfig


class AccountConfig(AppConfig):
    name = 'account'
    label = 'keima_account'  # 任意の重複しないラベル名

    def ready(self):
        import account.signals  # noqa: F401
