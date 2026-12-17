from decimal import Decimal
from io import BytesIO
from uuid import uuid4

from django import forms
from django.core.files.base import ContentFile
from PIL import Image, ImageOps

from .models import Dish


class DishForm(forms.ModelForm):
    image = forms.FileField(required=False)
    price = forms.DecimalField(min_value=Decimal("0.01"), max_digits=8, decimal_places=2)
    description = forms.CharField(max_length=600)

    class Meta:
        model = Dish
        fields = ["name", "description", "price", "category", "image", "available"]

    def clean_image(self):
        upload = self.files.get("image")
        if not upload:
            return self.instance.image
        if upload.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Размер фото не должен превышать 5 МБ.")
        try:
            with Image.open(upload, formats=["JPEG", "PNG"]) as src:
                if src.width * src.height > 16000000:
                    raise ValueError
                src.thumbnail((1600, 1600))
                out = BytesIO()
                ImageOps.exif_transpose(src).convert("RGB").save(out, "JPEG", quality=92)
                return ContentFile(out.getvalue(), name=uuid4().hex + ".jpg")
        except (OSError, ValueError, Image.DecompressionBombError):
            raise forms.ValidationError("Выберите корректное фото JPG или PNG до 16 мегапикселей.")
