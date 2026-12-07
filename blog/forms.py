from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import Comment, Post


class StyledFormMixin:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-select" if isinstance(field.widget, forms.Select) else "form-control")


class RegistrationForm(StyledFormMixin, UserCreationForm):
    email = forms.EmailField(max_length=254, widget=forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "you@example.com"}))
    first_name = forms.CharField(max_length=150, required=False, label="First name", widget=forms.TextInput(attrs={"autocomplete": "given-name"}))
    last_name = forms.CharField(max_length=150, required=False, label="Last name", widget=forms.TextInput(attrs={"autocomplete": "family-name"}))

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("first_name", "last_name", "username", "email", "password1", "password2")

    def clean_username(self):
        username = super().clean_username()
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("That username is already in use. Please choose another.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email


class LoginForm(StyledFormMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update({"autocomplete": "username", "placeholder": "Your username"})
        self.fields["password"].widget.attrs.update({"autocomplete": "current-password", "placeholder": "Your password"})


class PostForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Post
        fields = ("title", "category", "excerpt", "content", "cover_image", "cover_style", "status")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Give your story a thoughtful title", "autofocus": True}),
            "excerpt": forms.Textarea(attrs={"rows": 2, "placeholder": "A short invitation to keep reading (optional).", "maxlength": 300}),
            "content": forms.Textarea(attrs={"rows": 16, "placeholder": "Every good story begins with a first sentence…"}),
            "cover_image": forms.ClearableFileInput(attrs={"accept": "image/jpeg,image/png,image/webp"}),
        }
        labels = {"content": "Your story", "excerpt": "Short introduction", "cover_image": "Cover image (optional)", "cover_style": "Cover palette", "status": "Publication status"}
        help_texts = {
            "title": "5–200 characters. Your article link stays the same when you edit the title.",
            "content": "At least 40 characters. Separate paragraphs with a blank line; text is displayed safely.",
            "excerpt": "Up to 300 characters. Leave blank to use the opening of your story.",
            "cover_image": "JPEG, PNG or WebP, up to 5 MiB, 6000 pixels per side and 25 megapixels. Leave blank to use an illustrated cover.",
            "status": "Drafts are visible only to you. Published stories appear in the journal.",
        }

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 5:
            raise forms.ValidationError("Please use at least 5 characters for your title.")
        return title

    def clean_content(self):
        content = self.cleaned_data["content"].strip()
        if len(content) < 40:
            raise forms.ValidationError("Your story needs at least 40 characters.")
        return content


class CommentForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Comment
        fields = ("body",)
        labels = {"body": "Join the conversation"}
        widgets = {"body": forms.Textarea(attrs={"rows": 4, "maxlength": 2000, "placeholder": "Share a thoughtful response…"})}

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if len(body) < 2:
            raise forms.ValidationError("Please write a response of at least 2 characters.")
        return body
