from django.urls import path

from ai_agent import views

app_name = "ai_agent"

urlpatterns = [
    path("", views.chat_view, name="chat"),
]
