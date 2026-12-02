from django.conf import settings
from django.shortcuts import render
from django.contrib.auth.models import User
from django.contrib.admin.views.decorators import staff_member_required

# from django.utils.encoding import force_bytes, force_text


# from .forms import (
#    ProfileForm,
#   )


# Create your views here.


@staff_member_required(login_url=settings.LOGIN_URL)
def adminMenu(request):
    return render(request, "beedb/admin/adminMenu.html")


@staff_member_required(login_url=settings.LOGIN_URL)
def admBeekeepers(request):
    beeks = User.objects.all()
    context = {
        "beeks": beeks,
    }
    return render(request, "beedb/admin/admBeekeepers.html", context)
