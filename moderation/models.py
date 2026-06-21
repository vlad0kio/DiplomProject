from django.db import models
from django.contrib.auth.models import User


class Report(models.Model):
    TYPE_POST = 'post'
    TYPE_PRODUCT = 'product'
    TYPE_PROFILE = 'profile'

    REPORT_TYPES = [
        (TYPE_POST, 'Пост'),
        (TYPE_PRODUCT, 'Товар'),
        (TYPE_PROFILE, 'Профиль'),
    ]

    REASON_SPAM = 'spam'
    REASON_HARASSMENT = 'harassment'
    REASON_INAPPROPRIATE = 'inappropriate'
    REASON_FRAUD = 'fraud'
    REASON_OTHER = 'other'

    REASON_CHOICES = [
        (REASON_SPAM, 'Спам'),
        (REASON_HARASSMENT, 'Оскорбления / травля'),
        (REASON_INAPPROPRIATE, 'Неприемлемый контент'),
        (REASON_FRAUD, 'Мошенничество'),
        (REASON_OTHER, 'Другое'),
    ]

    STATUS_PENDING = 'pending'
    STATUS_DISMISSED = 'dismissed'
    STATUS_RESOLVED = 'resolved'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'На рассмотрении'),
        (STATUS_DISMISSED, 'Отклонена'),
        (STATUS_RESOLVED, 'Решена'),
    ]

    reporter = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='submitted_reports',
    )
    report_type = models.CharField(max_length=20, choices=REPORT_TYPES)
    target_id = models.PositiveIntegerField()
    reason = models.CharField(max_length=30, choices=REASON_CHOICES)
    details = models.TextField(blank=True, max_length=1000)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    moderator = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='moderated_reports',
    )
    moderator_note = models.TextField(blank=True, max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', 'created_at']),
            models.Index(fields=['report_type', 'target_id']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['reporter', 'report_type', 'target_id'],
                condition=models.Q(status='pending'),
                name='unique_pending_report_per_target',
            ),
        ]

    def __str__(self):
        return f'Жалоба #{self.id} ({self.get_report_type_display()})'
