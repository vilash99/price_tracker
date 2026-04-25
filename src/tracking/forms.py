from django import forms

from tracking.models import Product, TrackedItem


INPUT_CLASS = (
    'block w-full rounded-md border-0 px-3 py-2 text-sm text-slate-950 '
    'shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 '
    'focus:ring-2 focus:ring-inset focus:ring-indigo-600'
)

TEXTAREA_CLASS = (
    'block w-full rounded-md border-0 px-3 py-2 text-sm text-slate-950 '
    'shadow-sm ring-1 ring-inset ring-slate-300 placeholder:text-slate-400 '
    'focus:ring-2 focus:ring-inset focus:ring-indigo-600'
)

CHECKBOX_CLASS = (
    'h-4 w-4 rounded border-slate-300 text-indigo-600 '
    'focus:ring-2 focus:ring-indigo-600 focus:ring-offset-1'
)

ERROR_INPUT_CLASS = (
    'block w-full rounded-md border-0 px-3 py-2 text-sm text-slate-950 '
    'shadow-sm ring-1 ring-inset ring-rose-300 placeholder:text-slate-400 '
    'focus:ring-2 focus:ring-inset focus:ring-rose-600'
)


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name', 'sku', 'brand', 'description', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'Product name',
            }),
            'sku': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'Internal SKU',
            }),
            'brand': forms.TextInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'Brand',
            }),
            'description': forms.Textarea(attrs={
                'class': TEXTAREA_CLASS,
                'placeholder': 'Optional product notes',
                'rows': 4,
            }),
            'is_active': forms.CheckboxInput(attrs={'class': CHECKBOX_CLASS}),
        }


class TrackedItemForm(forms.ModelForm):
    product_name = forms.CharField(
        max_length=255,
        widget=forms.TextInput(attrs={
            'class': INPUT_CLASS,
            'placeholder': 'Enter product name',
        }),
    )

    class Meta:
        model = TrackedItem
        fields = [
            'competitor',
            'url',
            'product_name',
            'alert_price_below',
        ]
        widgets = {
            'competitor': forms.Select(attrs={'class': INPUT_CLASS}),
            'url': forms.URLInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'https://competitor.example/product',
            }),
            'alert_price_below': forms.NumberInput(attrs={
                'class': INPUT_CLASS,
                'placeholder': 'Optional threshold price',
                'step': '0.01',
            }),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

        for name, field in self.fields.items():
            if self.errors.get(name):
                existing = field.widget.attrs.get('class', '')
                field.widget.attrs['class'] = ERROR_INPUT_CLASS if existing else ERROR_INPUT_CLASS

    def save(self, commit=True):
        instance = super().save(commit=False)

        product_name = self.cleaned_data['product_name'].strip()
        defaults = {'is_active': True}

        product_queryset = Product.objects.all()
        if self.user is not None and getattr(self.user, 'is_authenticated', False):
            product_queryset = product_queryset.filter(owner=self.user)
            defaults['owner'] = self.user
        else:
            raise ValueError('TrackedItemForm.save() requires an authenticated user.')

        product, _ = product_queryset.get_or_create(
            name=product_name,
            defaults=defaults,
        )

        instance.product = product
        instance.display_name = product_name
        instance.is_active = True

        if commit:
            instance.save()

        return instance
