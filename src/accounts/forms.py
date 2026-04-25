from django import forms
from .models import User


INPUT_CLASS = (
    'w-full px-3 py-2 border border-gray-300 rounded-md bg-white '
    'text-gray-900 placeholder-gray-400 '
    'focus:outline-none focus:ring-2 focus:ring-gray-300 focus:border-gray-400'
)

SELECT_CLASS = (
    'w-full px-3 py-2 border border-gray-300 rounded-md bg-white '
    'text-gray-900 '
    'focus:outline-none focus:ring-2 focus:ring-gray-300 focus:border-gray-400'
)

CHECKBOX_CLASS = (
    'h-4 w-4 border-gray-300 rounded '
    'text-gray-900 focus:ring-2 focus:ring-gray-300 focus:ring-offset-1'
)


class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            'username', 'first_name', 'last_name', 'email', 'role', 'is_active'
        ]

        widgets = {
            'username': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'first_name': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'last_name': forms.TextInput(attrs={'class': INPUT_CLASS}),
            'email': forms.EmailInput(attrs={'class': INPUT_CLASS}),
            'role': forms.Select(attrs={'class': SELECT_CLASS}),
            'is_active': forms.CheckboxInput(attrs={'class': CHECKBOX_CLASS}),
        }
