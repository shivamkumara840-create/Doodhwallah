from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from django.db.models import Q

from .models import (
    Product, CustomerProfile, ContactMessage, Order, OrderItem, Feedback, Address,
    Payment, OrderTracking, CustomerAccount, AdminAccount
)


try:
    admin.site.unregister(User)
except admin.sites.NotRegistered:
    pass


class CustomerProfileInline(admin.StackedInline):
    model = CustomerProfile
    can_delete = False
    fk_name = "user"
    extra = 0
    fields = ("full_name", "phone", "address", "profile_picture")
    readonly_fields = ("full_name", "phone", "address", "profile_picture")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(CustomerAccount)
class CustomerAccountAdmin(UserAdmin):
    list_display = ("username", "email", "customer_name", "customer_phone", "is_active", "date_joined")
    list_filter = ("is_active", "date_joined")
    search_fields = ("username", "email", "first_name", "last_name", "profile__full_name", "profile__phone")
    ordering = ("-date_joined",)
    inlines = [CustomerProfileInline]
    actions = ("block_selected_customers", "unblock_selected_customers")
    readonly_fields = ("username", "first_name", "last_name", "email", "last_login", "date_joined")

    fieldsets = (
        ("Customer Account", {"fields": ("username", "first_name", "last_name", "email")}),
        ("Account Access", {"fields": ("is_active",)}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_staff=False, is_superuser=False).select_related("profile")

    def get_readonly_fields(self, request, obj=None):
        return self.readonly_fields if obj else ()

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def customer_name(self, obj):
        return getattr(getattr(obj, "profile", None), "full_name", "") or obj.get_full_name() or obj.username

    def customer_phone(self, obj):
        return getattr(getattr(obj, "profile", None), "phone", "")

    def block_selected_customers(self, request, queryset):
        count = queryset.update(is_active=False)
        self.message_user(request, f"{count} customer account(s) blocked successfully.")

    def unblock_selected_customers(self, request, queryset):
        count = queryset.update(is_active=True)
        self.message_user(request, f"{count} customer account(s) unblocked successfully.")

    customer_name.short_description = "Customer Name"
    customer_phone.short_description = "Phone"
    block_selected_customers.short_description = "Block selected customers"
    unblock_selected_customers.short_description = "Unblock selected customers"


@admin.register(AdminAccount)
class AdminAccountAdmin(UserAdmin):
    list_display = ("username", "email", "first_name", "last_name", "is_staff", "is_superuser", "is_active", "last_login")
    ordering = ("-date_joined",)

    def get_queryset(self, request):
        return super().get_queryset(request).filter(Q(is_staff=True) | Q(is_superuser=True))


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "price", "stock", "availability_status", "is_active")
    list_filter = ("category", "availability_status", "is_active")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "category")


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "created_at")
    search_fields = ("name", "email", "message")
    readonly_fields = ("created_at",)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


class PaymentInline(admin.StackedInline):
    model = Payment
    extra = 0


class OrderTrackingInline(admin.TabularInline):
    model = OrderTracking
    extra = 0
    readonly_fields = ("created_at",)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_id", "user", "total", "payment_method", "status", "created_at")
    list_filter = ("status", "payment_method", "created_at")
    search_fields = ("order_id", "user__username", "email", "phone")
    inlines = [OrderItemInline, PaymentInline, OrderTrackingInline]
    readonly_fields = ("created_at", "updated_at")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("payment_id", "order", "user", "payment_method", "amount", "status", "created_at")
    list_filter = ("status", "payment_method", "created_at")
    search_fields = ("payment_id", "order__order_id", "user__username", "transaction_ref")
    readonly_fields = ("created_at", "updated_at")


@admin.register(OrderTracking)
class OrderTrackingAdmin(admin.ModelAdmin):
    list_display = ("order", "status", "note", "updated_by", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("order__order_id", "note", "updated_by__username")
    readonly_fields = ("created_at",)


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("order", "user", "rating", "created_at")
    search_fields = ("order__order_id", "user__username", "message")
    readonly_fields = ("created_at",)


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ("user", "label", "pincode", "is_default", "updated_at")
    list_filter = ("is_default", "label")
    search_fields = ("user__username", "user__email", "house", "street", "pincode", "full_address")


admin.site.site_header = "Doodhwallah Admin"
admin.site.site_title = "Doodhwallah Admin"
admin.site.index_title = "Store Management"
