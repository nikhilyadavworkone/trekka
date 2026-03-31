from django.urls import path

from expenses import views

urlpatterns = [
    path("health/", views.health),
    path("folks/", views.folks),
    path("folks/<str:folk_id>/", views.folk_detail),
    path("events/", views.events),
    path("events/<str:event_id>/", views.event_detail),
    path("events/<str:event_id>/expenses/", views.event_expenses),
    path("events/<str:event_id>/expenses/<str:expense_id>/", views.event_expense_detail),
    path("events/<str:event_id>/balances/", views.event_balances),
    path("events/<str:event_id>/settlements/", views.event_settlements),
]
