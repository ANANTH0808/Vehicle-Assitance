from django import forms
from .models import ServiceRequest, Review


class ServiceRequestForm(forms.ModelForm):
    user_latitude = forms.DecimalField(
        max_digits=9, decimal_places=6,
        required=False,
        widget=forms.HiddenInput()
    )
    user_longitude = forms.DecimalField(
        max_digits=9, decimal_places=6,
        required=False,
        widget=forms.HiddenInput()
    )

    class Meta:
        model = ServiceRequest
        fields = [
            'vehicle_type', 'issue_type', 'description',
            'issue_image', 'user_latitude', 'user_longitude', 'user_address'
        ]
        widgets = {
            'vehicle_type': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-blue-500',
                'id': 'id_vehicle_type',
            }),
            'issue_type': forms.Select(attrs={
                'class': 'w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-blue-500',
                'id': 'id_issue_type',
            }),
            'description': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-blue-500',
                'rows': 3,
                'placeholder': 'Describe what happened with your vehicle...',
            }),
            'issue_image': forms.FileInput(attrs={
                'class': 'w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-blue-50 file:text-blue-700',
                'accept': 'image/*',
            }),
            'user_address': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-blue-500',
                'placeholder': 'Your current address (auto-detected or type manually)',
                'id': 'id_user_address',
            }),
        }


class ReviewForm(forms.ModelForm):
    rating = forms.ChoiceField(
        choices=[(i, i) for i in range(1, 6)],
        widget=forms.RadioSelect(attrs={'class': 'star-rating'}),
    )

    class Meta:
        model = Review
        fields = ['rating', 'comment']
        widgets = {
            'comment': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-blue-500',
                'rows': 3,
                'placeholder': 'Share your experience...',
            }),
        }


class CancelRequestForm(forms.Form):
    reason = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-red-500',
            'rows': 3,
            'placeholder': 'Why are you cancelling?',
        }),
        required=False,
    )
