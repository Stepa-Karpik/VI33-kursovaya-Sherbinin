import re

from django import forms


def validate_phone(value):
    if not re.fullmatch(r"\+7[0-9 ()-]+", value) or len(re.sub(r"\D", "", value)) != 11:
        raise forms.ValidationError("Введите телефон в формате +7 (900) 123-45-67.")


class Registration(forms.Form):
    email = forms.EmailField(max_length=254)
    name = forms.CharField(min_length=2, max_length=60)
    password = forms.CharField(max_length=128, min_length=8, strip=False)
    confirm = forms.CharField(max_length=128, strip=False)

    def clean(self):
        data = super().clean()
        pwd = data.get("password", "")
        if not (re.search("[a-zA-Z]", pwd) and re.search("[0-9]", pwd)):
            raise forms.ValidationError("В пароле нужны латинские буквы и цифры.")
        if pwd != data.get("confirm"):
            raise forms.ValidationError("Пароли не совпадают.")
        return data


class Profile(forms.Form):
    email = forms.EmailField(max_length=254)
    first_name = forms.CharField(min_length=2, max_length=60)
    last_name = forms.CharField(required=False, max_length=60)
    phone = forms.CharField(max_length=24, validators=[validate_phone], required=False)
    address = forms.CharField(max_length=250, required=False)

    def clean(self):
        data = super().clean()
        if len((data.get("first_name", "") + " " + data.get("last_name", "")).strip()) > 60:
            raise forms.ValidationError("Имя и фамилия вместе должны быть не длиннее 60 символов.")
        return data
