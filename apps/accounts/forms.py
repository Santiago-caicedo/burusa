from django.contrib.auth.forms import UserCreationForm
from django.forms import ModelForm

from .models import User


class UserCreateForm(UserCreationForm):
    class Meta:
        model = User
        fields = ["username", "first_name", "last_name", "role"]


class UserEditForm(ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "role", "is_active"]
