from django import forms
from inventory.models import Product, Category

class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name', 'code', 'barcode', 'category', 'brand', 'purchase_price', 'sale_price', 'image']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'code': forms.TextInput(attrs={'class': 'form-control'}),
            'barcode': forms.TextInput(attrs={'class': 'form-control'}),
            'category': forms.Select(attrs={'class': 'form-control'}),
            'brand': forms.TextInput(attrs={'class': 'form-control'}),
            'purchase_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'sale_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['code'].required = False
        self.fields['barcode'].required = False

    def clean(self):
        cleaned_data = super().clean()
        purchase_price = cleaned_data.get('purchase_price')
        sale_price = cleaned_data.get('sale_price')

        if purchase_price is not None and sale_price is not None:
            if sale_price < purchase_price:
                raise forms.ValidationError("El precio de venta no puede ser menor que el precio/costo de compra.")

        code = (cleaned_data.get('code') or '').strip()
        barcode = (cleaned_data.get('barcode') or '').strip()
        cleaned_data['code'] = code
        cleaned_data['barcode'] = barcode
        company = getattr(self.instance, 'company', None)
        if code and company is not None:
            exists = Product.objects.filter(company=company, code=code).exclude(pk=self.instance.pk).exists()
            if exists:
                raise forms.ValidationError("Ya existe un producto con este código interno en esta empresa.")
        if barcode and company is not None:
            exists = Product.objects.filter(company=company, barcode=barcode).exclude(pk=self.instance.pk).exists()
            if exists:
                raise forms.ValidationError("Ya existe un producto con este código de barras en esta empresa.")

        return cleaned_data
