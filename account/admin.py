from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from account.models import 登録者 

# Register your models here.
admin.site.register(登録者, UserAdmin)
