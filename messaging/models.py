import uuid

from django.db import models
from django.contrib.auth.models import User
from django.db.models import Q


class Conversation(models.Model):
    participants = models.ManyToManyField(User, related_name='conversations')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']

    def __str__(self):
        participants = self.participants.all()
        return f"Беседа: {', '.join([p.username for p in participants])}"

    def get_other_participant(self, user):
        return self.participants.exclude(id=user.id).first()

    def get_last_message(self):
        return self.messages.filter(is_deleted=False).order_by('-created_at').first()


class Message(models.Model):
    ATTACHMENT_POST = 'post'
    ATTACHMENT_PRODUCT = 'product'
    ATTACHMENT_CHOICES = [
        ('', 'Без вложения'),
        (ATTACHMENT_POST, 'Пост'),
        (ATTACHMENT_PRODUCT, 'Товар'),
    ]

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sent_messages')
    text = models.TextField(blank=True)
    attachment_type = models.CharField(max_length=10, choices=ATTACHMENT_CHOICES, blank=True, default='')
    attachment_id = models.PositiveIntegerField(null=True, blank=True)
    is_read = models.BooleanField(default=False)
    is_deleted = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    edited_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"Сообщение от {self.sender.username}: {self.text[:50]}..."

    @property
    def is_edited(self):
        return self.edited_at is not None

    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.save(update_fields=['is_read', 'updated_at'])


class GuestClient(models.Model):
    """Постоянный профиль гостя в браузере (по cookie-токену)."""
    token = models.CharField(max_length=40, unique=True, db_index=True)
    name = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Гостевой профиль'
        verbose_name_plural = 'Гостевые профили'

    def __str__(self):
        return self.name or f'Гость {self.token[:8]}'


class GuestConversation(models.Model):
    access_key = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, db_index=True)
    guest_token = models.CharField(max_length=40, db_index=True)
    guest_session_key = models.CharField(max_length=40, blank=True, db_index=True)
    guest_name = models.CharField(max_length=120)
    guest_email = models.EmailField(blank=True)
    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='guest_conversations',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        unique_together = [('guest_token', 'recipient')]
        verbose_name = 'Гостевая переписка'
        verbose_name_plural = 'Гостевые переписки'

    def __str__(self):
        return f'Гость {self.guest_name} → {self.recipient.username}'

    def get_last_message(self):
        return self.messages.order_by('-created_at').first()


class GuestMessage(models.Model):
    conversation = models.ForeignKey(
        GuestConversation,
        on_delete=models.CASCADE,
        related_name='messages',
    )
    sender_is_guest = models.BooleanField(default=True)
    sender_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='guest_chat_replies',
    )
    text = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = 'Гостевое сообщение'
        verbose_name_plural = 'Гостевые сообщения'

    def __str__(self):
        who = self.conversation.guest_name if self.sender_is_guest else (
            self.sender_user.username if self.sender_user else 'Пользователь'
        )
        return f'{who}: {self.text[:40]}'


class SupportConversation(models.Model):
    STATUS_OPEN = 'open'
    STATUS_CLOSED = 'closed'
    STATUS_CHOICES = [
        (STATUS_OPEN, 'Открыт'),
        (STATUS_CLOSED, 'Закрыт'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='support_conversations',
    )
    guest_token = models.CharField(max_length=40, blank=True, db_index=True)
    guest_session_key = models.CharField(max_length=40, blank=True, db_index=True)
    guest_name = models.CharField(max_length=120, blank=True)
    guest_email = models.EmailField(blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_OPEN)
    assigned_to = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_support_conversations',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-updated_at']
        verbose_name = 'Обращение в поддержку'
        verbose_name_plural = 'Обращения в поддержку'

    def __str__(self):
        if self.user:
            return f'Поддержка: {self.user.username}'
        return f'Поддержка: гость {self.guest_name or (self.guest_token or self.guest_session_key or "")[:8]}'

    @property
    def client_display(self):
        if self.user:
            return self.user.get_full_name() or self.user.username
        return self.guest_name or 'Гость'

    def get_last_message(self):
        return self.messages.order_by('-created_at').first()


class SupportMessage(models.Model):
    SENDER_CLIENT = 'client'
    SENDER_STAFF = 'staff'
    SENDER_CHOICES = [
        (SENDER_CLIENT, 'Клиент'),
        (SENDER_STAFF, 'Сотрудник'),
    ]

    conversation = models.ForeignKey(
        SupportConversation,
        on_delete=models.CASCADE,
        related_name='messages',
    )
    sender_type = models.CharField(max_length=10, choices=SENDER_CHOICES)
    sender_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='support_messages_sent',
    )
    text = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        verbose_name = 'Сообщение поддержки'
        verbose_name_plural = 'Сообщения поддержки'

    def __str__(self):
        return f'{self.get_sender_type_display()}: {self.text[:40]}'