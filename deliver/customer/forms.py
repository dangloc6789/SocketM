from django import forms


class OrderForm(forms.Form):
    name = forms.CharField(max_length=50)
    email = forms.EmailField(max_length=254)
    street = forms.CharField(max_length=50)
    city = forms.CharField(max_length=50)
    district = forms.CharField(max_length=20)
    zip = forms.CharField(max_length=10)
