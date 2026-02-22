from django.urls import path
from . import views

urlpatterns=[
    # Registration form at root URL
    path('', views.visitor_registration, name='home'),  # localhost:8000 → registration form
    
    # Login page at /login
    path('login/', views.login_view, name='login'),  # localhost:8000/login → login page
    
    # Dashboard at /dashboard (NOT /home)
    path('dashboard/', views.dashboard_view, name='dashboard'),  # localhost:8000/dashboard → dashboard
    
    # Logout
    path('logout/', views.logout_view, name='logout'),  # localhost:8000/logout → logout
    
    # Keep other URLs
    path('api/scheduled-meets/', views.api_scheduled_meets, name='api_scheduled_meets'),
    path('view-document/<int:visitor_id>/', views.view_document, name='view_document'),
]