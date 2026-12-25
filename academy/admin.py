from django.contrib import admin
from django.db import transaction
from django.utils import timezone
from datetime import timedelta
from .models import (
    TelegramUser,
    CoursePlan,
    CoursePreview,
    Lesson,
    Payment,
    CardSettings,
    WalletTransaction,
    CourseChannel,
    PremiumRequest,
    LiveLesson,
    BotSetting,
    ReferralSetting,
    ReferralEarning,
    VideoOrder,
    AdOrder,
    SupportMessage,
    MediaAsset,
    ServiceOrder,
    Feedback,
)

@admin.register(TelegramUser)
class TelegramUserAdmin(admin.ModelAdmin):
    list_display = ("telegram_id", "full_name", "phone", "username", "active_plan", "balance", "joined_at", "is_blocked")
    search_fields = ("telegram_id", "full_name", "phone", "username")
    list_filter = ("is_blocked", "active_plan")

@admin.register(CoursePlan)
class CoursePlanAdmin(admin.ModelAdmin):
    list_display = ("title", "price", "is_active", "sort_order")
    list_editable = ("price", "is_active", "sort_order")
    filter_horizontal = ()

@admin.register(CoursePreview)
class CoursePreviewAdmin(admin.ModelAdmin):
    list_display = ("title", "sort_order", "is_active")
    list_editable = ("sort_order", "is_active")
    search_fields = ("title", "telegram_file_id")

@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "plan", "module", "order", "is_published", "is_bonus")
    list_filter = ("plan", "is_published", "is_bonus")
    list_editable = ("order", "is_published", "is_bonus")
    filter_horizontal = ("access_plans",)

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "plan", "amount", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("user__telegram_id", "user__full_name")
    actions = ["approve_payments"]
    @admin.action(description="Tanlangan to'lovlarni tasdiqlash")
    def approve_payments(self, request, queryset):
        with transaction.atomic():
            for payment in queryset.select_for_update().select_related("user", "plan").filter(status="pending"):
                payment.status = "approved"
                payment.reviewed_at = timezone.now()
                payment.save(update_fields=["status", "reviewed_at"])
                payment.user.active_plan = payment.plan
                payment.user.active_until = timezone.now() + timedelta(days=365)
                payment.user.save(update_fields=["active_plan", "active_until"])

@admin.register(ServiceOrder)
class ServiceOrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "service_type", "status", "created_at")
    list_filter = ("status", "service_type")

@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "kind", "is_answered", "created_at")
    list_filter = ("kind", "is_answered")

@admin.register(CardSettings)
class CardSettingsAdmin(admin.ModelAdmin):
    list_display = ("card_number", "card_owner", "updated_at")

@admin.register(WalletTransaction)
class WalletTransactionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "kind", "amount", "status", "created_at")
    list_filter = ("kind", "status")
    search_fields = ("user__telegram_id", "user__username")
    actions = ["approve_deposits", "reject_deposits"]

    @admin.action(description="Tanlangan hamyon to'ldirishlarini tasdiqlash")
    def approve_deposits(self, request, queryset):
        with transaction.atomic():
            for item in queryset.select_for_update().select_related("user").filter(kind="deposit", status="pending"):
                item.status = "completed"
                item.save(update_fields=["status"])
                item.user.balance += item.amount
                item.user.save(update_fields=["balance"])

    @admin.action(description="Tanlangan hamyon to'ldirishlarini rad etish")
    def reject_deposits(self, request, queryset):
        queryset.filter(kind="deposit", status="pending").update(status="rejected")

@admin.register(CourseChannel)
class CourseChannelAdmin(admin.ModelAdmin):
    list_display = ("plan", "name", "chat_id", "is_active")
    list_filter = ("is_active",)

@admin.register(PremiumRequest)
class PremiumRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "service_type", "status", "created_at")
    list_filter = ("status", "service_type")

@admin.register(LiveLesson)
class LiveLessonAdmin(admin.ModelAdmin):
    list_display = ("title", "starts_at", "is_published")
    list_filter = ("is_published",)

@admin.register(BotSetting)
class BotSettingAdmin(admin.ModelAdmin):
    list_display = ("course_name", "updated_at")

@admin.register(ReferralSetting)
class ReferralSettingAdmin(admin.ModelAdmin):
    list_display = ("percent", "updated_at")

@admin.register(ReferralEarning)
class ReferralEarningAdmin(admin.ModelAdmin):
    list_display = ("referrer", "referred_user", "amount", "source", "created_at")
    list_filter = ("source",)

@admin.register(VideoOrder)
class VideoOrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "duration_label", "price", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("user__telegram_id", "duration_label")

@admin.register(AdOrder)
class AdOrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "package_name", "price", "status", "created_at")
    list_filter = ("status",)

@admin.register(SupportMessage)
class SupportMessageAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "direction", "message_type", "created_at")
    list_filter = ("direction", "message_type")

@admin.register(MediaAsset)
class MediaAssetAdmin(admin.ModelAdmin):
    list_display = ("key", "title", "is_active", "updated_at")
    list_filter = ("is_active",)
