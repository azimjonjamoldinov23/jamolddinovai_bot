from django.db import models

class TelegramUser(models.Model):
    telegram_id = models.BigIntegerField(unique=True)
    username = models.CharField(max_length=100, blank=True)
    full_name = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    joined_at = models.DateTimeField(auto_now_add=True)
    is_blocked = models.BooleanField(default=False)
    balance = models.PositiveIntegerField(default=0)
    active_plan = models.ForeignKey(
        "CoursePlan",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="active_users",
    )
    active_until = models.DateTimeField(null=True, blank=True)
    referral_code = models.CharField(max_length=32, unique=True, blank=True)
    referred_by = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="referrals",
    )
    def __str__(self):
        return f"{self.full_name or self.telegram_id} ({self.telegram_id})"

class CoursePlan(models.Model):
    title = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    price = models.PositiveIntegerField(default=0, help_text="Narx so'mda")
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    def __str__(self):
        return f"{self.title} — {self.price:,} so'm"

class Lesson(models.Model):
    plan = models.ForeignKey(CoursePlan, on_delete=models.CASCADE, related_name="lessons")
    access_plans = models.ManyToManyField(
        CoursePlan,
        blank=True,
        related_name="accessible_lessons",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    telegram_file_id = models.CharField(max_length=300, blank=True, help_text="Telegram video/document file_id")
    module = models.PositiveSmallIntegerField(default=0)
    order = models.PositiveSmallIntegerField(default=1)
    is_published = models.BooleanField(default=False)
    is_bonus = models.BooleanField(default=False)
    class Meta:
        ordering = ["order"]
    def __str__(self):
        return self.title

class CoursePreview(models.Model):
    title = models.CharField(max_length=120)
    telegram_file_id = models.CharField(
        max_length=300,
        help_text="Telegram video file_id",
    )
    sort_order = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        return self.title

class CardSettings(models.Model):
    card_number = models.CharField(max_length=30)
    card_owner = models.CharField(max_length=120)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.card_number

class WalletTransaction(models.Model):
    TYPES = [
        ("deposit", "Hamyon to'ldirish"),
        ("purchase", "Tarif xaridi"),
        ("refund", "Qaytarish"),
    ]
    STATUSES = [
        ("pending", "Kutilmoqda"),
        ("completed", "Tugallangan"),
        ("rejected", "Rad etilgan"),
    ]
    user = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name="wallet_transactions",
    )
    kind = models.CharField(max_length=12, choices=TYPES)
    amount = models.PositiveIntegerField()
    status = models.CharField(max_length=12, choices=STATUSES, default="pending")
    receipt_file_id = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    payment = models.OneToOneField(
        "Payment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="wallet_transaction",
    )

    def __str__(self):
        return f"{self.user.telegram_id} · {self.amount:,} · {self.status}"

class CourseChannel(models.Model):
    plan = models.OneToOneField(
        CoursePlan,
        on_delete=models.CASCADE,
        related_name="channel",
    )
    chat_id = models.CharField(
        max_length=100,
        help_text="Masalan: -1001234567890",
    )
    name = models.CharField(max_length=120)
    invite_expire_seconds = models.PositiveIntegerField(default=86400)
    invite_member_limit = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.plan.title} · {self.name}"

class PremiumRequest(models.Model):
    STATUSES = [
        ("new", "Yangi"),
        ("in_progress", "Ko'rib chiqilmoqda"),
        ("done", "Bajarildi"),
    ]
    user = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name="premium_requests",
    )
    service_type = models.CharField(max_length=120)
    message = models.TextField()
    status = models.CharField(max_length=15, choices=STATUSES, default="new")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.service_type} · {self.user.telegram_id}"

class LiveLesson(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    starts_at = models.DateTimeField()
    is_published = models.BooleanField(default=True)

    def __str__(self):
        return self.title

class BotSetting(models.Model):
    course_name = models.CharField(max_length=120, default="JAMOLDDINOV.AI")
    course_description = models.TextField(blank=True)
    welcome_text = models.TextField(blank=True)
    help_text = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.course_name

class Payment(models.Model):
    STATUS = [("pending", "Kutilmoqda"), ("approved", "Tasdiqlandi"), ("rejected", "Rad etildi")]
    user = models.ForeignKey(TelegramUser, on_delete=models.CASCADE, related_name="payments")
    plan = models.ForeignKey(CoursePlan, on_delete=models.PROTECT)
    amount = models.PositiveIntegerField()
    receipt_file_id = models.CharField(max_length=300, blank=True)
    receipt_type = models.CharField(max_length=10, blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    def __str__(self):
        return f"#{self.pk} {self.user} {self.amount} ({self.status})"

class ServiceOrder(models.Model):
    STATUS = [("new", "Yangi"), ("in_progress", "Jarayonda"), ("done", "Tayyor"), ("cancelled", "Bekor")]
    user = models.ForeignKey(TelegramUser, on_delete=models.CASCADE, related_name="orders")
    service_type = models.CharField(max_length=100)
    duration = models.CharField(max_length=50, blank=True)
    brief = models.TextField()
    status = models.CharField(max_length=15, choices=STATUS, default="new")
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return f"Buyurtma #{self.pk} — {self.service_type}"

class Feedback(models.Model):
    user = models.ForeignKey(TelegramUser, on_delete=models.CASCADE)
    kind = models.CharField(max_length=30)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_answered = models.BooleanField(default=False)
    def __str__(self):
        return f"{self.kind}: {self.user}"


class ReferralSetting(models.Model):
    percent = models.PositiveSmallIntegerField(default=10)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.percent}%"


class ReferralEarning(models.Model):
    referrer = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name="referral_earnings",
    )
    referred_user = models.ForeignKey(
        TelegramUser,
        on_delete=models.CASCADE,
        related_name="generated_referral_earnings",
    )
    amount = models.PositiveIntegerField()
    source = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.referrer.telegram_id} — {self.amount:,}"


class VideoOrder(models.Model):
    STATUSES = [
        ("pending", "To‘lov tekshirilmoqda"),
        ("approved", "To‘lov tasdiqlangan"),
        ("working", "Bajarilmoqda"),
        ("done", "Tayyor"),
        ("rejected", "Rad etilgan"),
    ]
    user = models.ForeignKey(TelegramUser, on_delete=models.CASCADE, related_name="video_orders")
    duration_label = models.CharField(max_length=30)
    seconds = models.PositiveIntegerField()
    price = models.PositiveIntegerField()
    receipt_file_id = models.CharField(max_length=300, blank=True)
    receipt_type = models.CharField(max_length=10, blank=True)
    brief = models.TextField(blank=True)
    deliverable_file_id = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=12, choices=STATUSES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Video #{self.pk} · {self.user.telegram_id} · {self.status}"


class AdOrder(models.Model):
    STATUSES = [
        ("pending", "To‘lov tekshirilmoqda"),
        ("approved", "To‘lov tasdiqlangan"),
        ("working", "Bajarilmoqda"),
        ("done", "Tayyor"),
        ("rejected", "Rad etilgan"),
    ]
    user = models.ForeignKey(TelegramUser, on_delete=models.CASCADE, related_name="ad_orders")
    package_name = models.CharField(max_length=100)
    price = models.PositiveIntegerField()
    details = models.TextField(blank=True)
    receipt_file_id = models.CharField(max_length=300, blank=True)
    receipt_type = models.CharField(max_length=10, blank=True)
    status = models.CharField(max_length=12, choices=STATUSES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Reklama #{self.pk} · {self.user.telegram_id} · {self.status}"


class SupportMessage(models.Model):
    DIRECTIONS = [("user", "Foydalanuvchi"), ("admin", "Admin")]
    TYPES = [("text", "Matn"), ("photo", "Rasm"), ("video", "Video"), ("document", "Hujjat"), ("voice", "Ovoz")]
    user = models.ForeignKey(TelegramUser, on_delete=models.CASCADE, related_name="support_messages")
    direction = models.CharField(max_length=10, choices=DIRECTIONS)
    message_type = models.CharField(max_length=10, choices=TYPES)
    text = models.TextField(blank=True)
    file_id = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.direction} · {self.user.telegram_id}"


class MediaAsset(models.Model):
    KEYS = [
        ("main", "Asosiy menyu"),
        ("course", "AI kurs"),
        ("start", "START tarifi"),
        ("plus", "PLUS tarifi"),
        ("premium", "PREMIUM tarifi"),
        ("video", "AI video buyurtma"),
        ("ads", "Reklama"),
        ("lessons", "Kurs darslari"),
        ("admin", "Admin panel"),
    ]
    key = models.CharField(max_length=30, choices=KEYS, unique=True)
    title = models.CharField(max_length=120)
    telegram_file_id = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.get_key_display()} · {self.title}"

class BotFSMState(models.Model):
    """Persistent aiogram FSM state shared across process restarts."""

    key = models.CharField(max_length=64, primary_key=True)
    state = models.CharField(max_length=255, null=True, blank=True)
    data = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "academy_botfsmstate"

    def __str__(self):
        return self.key
