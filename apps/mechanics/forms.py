from django import forms
from django.contrib.auth import get_user_model
from .models import MechanicProfile

User = get_user_model()


class MechanicRegistrationForm(forms.ModelForm):
    name = forms.CharField(max_length=150, widget=forms.TextInput(attrs={
        'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500',
        'placeholder': 'Full Name',
    }))
    email = forms.EmailField(widget=forms.EmailInput(attrs={
        'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500',
        'placeholder': 'Email Address',
    }))
    phone = forms.CharField(max_length=15, widget=forms.TextInput(attrs={
        'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500',
        'placeholder': 'Phone Number',
    }))
    password = forms.CharField(widget=forms.PasswordInput(attrs={
        'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500',
        'placeholder': 'Password',
    }))
    confirm_password = forms.CharField(widget=forms.PasswordInput(attrs={
        'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500',
        'placeholder': 'Confirm Password',
    }))

    class Meta:
        model = MechanicProfile
        fields = ['vehicle_types_supported', 'experience_years', 'bio', 'id_proof', 'certificate']
        widgets = {
            'vehicle_types_supported': forms.Select(attrs={
                'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500',
            }),
            'experience_years': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500',
                'placeholder': 'Years of experience',
            }),
            'bio': forms.Textarea(attrs={
                'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500',
                'rows': 3,
                'placeholder': 'Brief about your skills and expertise',
            }),
        }

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('password') != cleaned.get('confirm_password'):
            raise forms.ValidationError('Passwords do not match.')
        return cleaned

    def save(self, commit=True):
        data = self.cleaned_data
        user = User.objects.create_user(
            email=data['email'],
            password=data['password'],
            name=data['name'],
            phone=data['phone'],
            role=User.Role.MECHANIC,
        )
        profile = super().save(commit=False)
        profile.user = user
        if commit:
            profile.save()
        return profile


class MechanicProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = MechanicProfile
        fields = ['bio', 'experience_years', 'vehicle_types_supported', 'workshop_image']
        widgets = {
            'bio': forms.Textarea(attrs={
                'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500',
                'rows': 3,
            }),
            'experience_years': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500',
            }),
            'vehicle_types_supported': forms.Select(attrs={
                'class': 'w-full px-4 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-orange-500',
            }),
        }
