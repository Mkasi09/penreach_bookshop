from django import forms
from django.core.validators import RegexValidator

class CheckoutForm(forms.Form):
    full_name = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your full name',
            'required': True
        }),
        validators=[
            RegexValidator(
                regex=r'^[a-zA-Z\s]+$',
                message='Please enter a valid name with letters only.'
            )
        ]
    )
    
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your email address',
            'required': True
        })
    )
    
    phone = forms.CharField(
        max_length=15,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your phone number',
            'required': True
        }),
        validators=[
            RegexValidator(
                regex=r'^\+?1?\d{9,15}$',
                message='Please enter a valid phone number.'
            )
        ]
    )
    
    address = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Enter your complete delivery address',
            'required': True
        })
    )
    
    def clean_full_name(self):
        full_name = self.cleaned_data.get('full_name')
        if not full_name or len(full_name.strip()) < 2:
            raise forms.ValidationError('Please enter your full name.')
        return full_name.strip()
    
    def clean_phone(self):
        phone = self.cleaned_data.get('phone')
        if not phone or len(phone.strip()) < 10:
            raise forms.ValidationError('Please enter a valid phone number.')
        return phone.strip()
    
    def clean_address(self):
        address = self.cleaned_data.get('address')
        if not address or len(address.strip()) < 10:
            raise forms.ValidationError('Please enter a complete delivery address.')
        return address.strip()
