from django.contrib.auth.models import User
from django.db import models
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.text import slugify


class Festival(models.Model):
    TYPE_OFFLINE = 'offline'
    TYPE_ONLINE = 'online'
    EVENT_TYPE_CHOICES = [
        (TYPE_OFFLINE, 'Очный (с местом)'),
        (TYPE_ONLINE, 'Онлайн'),
    ]

    ORGANIZER_ADMIN = 'admin'
    ORGANIZER_COMMUNITY = 'community'
    ORGANIZER_CHOICES = [
        (ORGANIZER_ADMIN, 'Администрация'),
        (ORGANIZER_COMMUNITY, 'Сообщество'),
    ]

    title = models.CharField('Название', max_length=200)
    slug = models.SlugField('URL', max_length=220, unique=True, blank=True)
    hashtag = models.CharField('Хештег', max_length=80, blank=True, db_index=True)
    description = models.TextField('Описание')
    event_type = models.CharField(
        'Формат',
        max_length=10,
        choices=EVENT_TYPE_CHOICES,
        default=TYPE_OFFLINE,
    )
    location = models.CharField('Место проведения', max_length=300, blank=True)
    start_date = models.DateField('Дата начала')
    end_date = models.DateField('Дата окончания', null=True, blank=True)
    cover_image = models.ImageField('Обложка', upload_to='festivals/', blank=True, null=True)
    organizer_type = models.CharField(
        'Тип организатора',
        max_length=20,
        choices=ORGANIZER_CHOICES,
        default=ORGANIZER_ADMIN,
    )
    organizer_name = models.CharField('Название организатора', max_length=200, blank=True)
    community_user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='community_festivals',
        verbose_name='Сообщество (пользователь)',
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_festivals',
        verbose_name='Создал',
    )
    is_published = models.BooleanField('Опубликован', default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['start_date', '-created_at']
        verbose_name = 'Фестиваль'
        verbose_name_plural = 'Фестивали'

    @classmethod
    def annotate_end_date(cls, queryset):
        return queryset.annotate(ends_on=Coalesce('end_date', 'start_date'))

    @property
    def effective_end_date(self):
        return self.end_date or self.start_date

    def is_active_on(self, day=None):
        day = day or timezone.localdate()
        return self.start_date <= day <= self.effective_end_date

    def is_past_on(self, day=None):
        day = day or timezone.localdate()
        return self.effective_end_date < day

    @property
    def is_ongoing(self):
        return self.is_active_on() and self.start_date < timezone.localdate()

    @property
    def display_date_range(self):
        if self.end_date and self.end_date != self.start_date:
            return f'{self.start_date:%d.%m.%Y} — {self.end_date:%d.%m.%Y}'
        return f'{self.start_date:%d.%m.%Y}'

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        from .festival_utils import normalize_hashtag

        if not self.hashtag:
            self.hashtag = normalize_hashtag('', self.title)
        else:
            self.hashtag = normalize_hashtag(self.hashtag, self.title)
        if not self.slug:
            base = slugify(self.title) or 'festival'
            slug = base
            counter = 1
            while Festival.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def display_organizer(self):
        if self.organizer_type == self.ORGANIZER_COMMUNITY:
            if self.community_user:
                return self.community_user.get_full_name() or self.community_user.username
            return self.organizer_name or 'Сообщество'
        return self.organizer_name or 'Администрация Woody'

    @property
    def is_online(self):
        return self.event_type == self.TYPE_ONLINE

    @property
    def hashtag_display(self):
        return f'#{self.hashtag}' if self.hashtag else ''

    @property
    def display_location(self):
        if self.is_online:
            return 'Онлайн'
        return self.location or 'Место уточняется'


class FestivalProposal(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'На рассмотрении'),
        (STATUS_APPROVED, 'Одобрено'),
        (STATUS_REJECTED, 'Отклонено'),
    ]

    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='festival_proposals',
        verbose_name='Пользователь',
    )
    guest_name = models.CharField('Имя гостя', max_length=120, blank=True)
    guest_email = models.EmailField('Email гостя', blank=True)
    guest_session_key = models.CharField('Сессия гостя', max_length=40, blank=True)
    title = models.CharField('Название фестиваля', max_length=200)
    hashtag = models.CharField('Хештег', max_length=80, blank=True)
    description = models.TextField('Описание')
    event_type = models.CharField(
        'Формат',
        max_length=10,
        choices=Festival.EVENT_TYPE_CHOICES,
        default=Festival.TYPE_OFFLINE,
    )
    location = models.CharField('Место', max_length=300, blank=True)
    proposed_start = models.DateField('Дата начала', null=True, blank=True)
    proposed_end = models.DateField('Дата окончания', null=True, blank=True)
    organizer_type = models.CharField(
        'Тип организатора',
        max_length=20,
        choices=Festival.ORGANIZER_CHOICES,
        default=Festival.ORGANIZER_COMMUNITY,
    )
    organizer_name = models.CharField('Название организатора', max_length=200, blank=True)
    community_name = models.CharField('Название сообщества', max_length=200, blank=True)
    cover_image = models.ImageField('Обложка', upload_to='festival_proposals/', blank=True, null=True)
    message = models.TextField('Комментарий для администраторов', blank=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
    )
    admin_note = models.TextField('Заметка администратора', blank=True)
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_festival_proposals',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Предложение фестиваля'
        verbose_name_plural = 'Предложения фестивалей'

    def __str__(self):
        return f'{self.title} ({self.get_status_display()})'

    @property
    def submitter_display(self):
        if self.user:
            return self.user.get_full_name() or self.user.username
        return self.guest_name or 'Гость'

    @property
    def is_online(self):
        return self.event_type == Festival.TYPE_ONLINE

    @property
    def hashtag_display(self):
        if self.hashtag:
            return f'#{self.hashtag}'
        return ''

    @property
    def display_location(self):
        if self.is_online:
            return 'Онлайн'
        return self.location or 'Место уточняется'

    @property
    def display_organizer(self):
        if self.organizer_type == Festival.ORGANIZER_COMMUNITY:
            return self.organizer_name or self.community_name or 'Сообщество'
        return self.organizer_name or 'Администрация Woody'
