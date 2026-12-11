from django.urls import path

from . import views

app_name = "ops"
urlpatterns = [
    path("", views.board, name="board"),
    path("pulse/", views.pulse, name="pulse"),
    path("orders/<int:pk>/", views.order, name="order"),
    path("orders/<int:pk>/move/", views.move, name="move"),
    path("sales/", views.sales, name="sales"),
]
