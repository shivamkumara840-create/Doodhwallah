from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.conf.urls.static import static

from dairy import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("admin-dashboard/", views.admin_dashboard, name="admin_dashboard"),
    path("admin-dashboard", views.admin_dashboard),
    path("admin-logout/", views.admin_logout, name="admin_logout"),
    path("", views.index, name="index"),
    path("products/", views.products, name="products"),
    path("product/", views.product, name="product"),
    path("products/<slug:product_id>/", views.product_detail, name="product_detail"),
    path("cart/", views.cart, name="cart"),
    path("location/", views.location, name="location"),
    path("address/", views.address, name="address"),
    path("api/save-address/", views.save_address, name="save_address"),
    path("address/<int:address_id>/delete/", views.delete_address, name="delete_address"),
    path("payment/", views.payment, name="payment"),
    path("checkout/", views.checkout, name="checkout"),
    path("checkout-summary/", views.checkout_summary, name="checkout-summary"),
    path("login/", views.login, name="login"),
    path("signup/", views.signup, name="signup"),
    path("logout/", views.logout_view, name="logout"),
    path("account/", views.account, name="account"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("profile/", views.account, name="profile"),
    path("account/edit/", views.edit_profile, name="edit_profile"),
    path("orders/", views.orders, name="orders"),
    path("orders/<str:order_id>/feedback/", views.submit_feedback, name="submit_feedback"),
    path("api/create-order/", views.create_order, name="create_order"),
    path("contact/", views.contact, name="contact"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
