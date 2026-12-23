from django import forms

from .models import CashAccount, Expense


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ["date", "concept", "category", "amount", "method", "reference"]
        widgets = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}


class CashAccountForm(forms.ModelForm):
    class Meta:
        model = CashAccount
        fields = ["opening_balance"]
