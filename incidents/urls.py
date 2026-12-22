from django.urls import path
from . import views

urlpatterns = [
    path("report/", views.report_accident),
    path("report/<uuid:incident_id>/status/", views.report_status),
]