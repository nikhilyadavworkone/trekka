from django.urls import path

from expenses import web_views

app_name = "expenses"

urlpatterns = [
    path("", web_views.dashboard, name="dashboard"),
    path("events/", web_views.event_list, name="event_list"),
    path("events/new/", web_views.event_create, name="event_create"),
    path("events/<str:event_id>/", web_views.event_detail, name="event_detail"),
    path("events/<str:event_id>/delete/", web_views.event_delete, name="event_delete"),
    path("events/<str:event_id>/expenses/new/", web_views.expense_create, name="expense_create"),
    path(
        "events/<str:event_id>/expenses/<str:expense_id>/",
        web_views.expense_detail,
        name="expense_detail",
    ),
    path(
        "events/<str:event_id>/expenses/<str:expense_id>/delete/",
        web_views.expense_delete,
        name="expense_delete",
    ),
    path("folks/", web_views.folk_list, name="folk_list"),
    path("folks/new/", web_views.folk_create, name="folk_create"),
    path("folks/<str:folk_id>/edit/", web_views.folk_edit, name="folk_edit"),
    path("folks/<str:folk_id>/delete/", web_views.folk_delete, name="folk_delete"),
]
