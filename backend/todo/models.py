from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector, SearchVectorField
from django.db import models


class Category(models.Model):
    slug = models.SlugField(max_length=50, unique=True, verbose_name="Slug")
    name = models.CharField(max_length=50, verbose_name="Name")

    class Meta:
        ordering = ["id"]
        verbose_name = "Category"
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name


class Task(models.Model):
    class Priority(models.IntegerChoices):
        LOW = 1, "Low"
        MIDDLE = 2, "Middle"
        HIGH = 3, "High"

    creator = models.IntegerField(verbose_name="Creator")
    title = models.CharField(max_length=200, verbose_name="Title")
    body = models.TextField(verbose_name="Body")
    completed = models.BooleanField(default=False, verbose_name="Completed")
    overdue_notified = models.BooleanField(
        default=False, verbose_name="Overdue notified"
    )
    deadline = models.DateTimeField(verbose_name="Deadline")
    priority = models.PositiveSmallIntegerField(
        choices=Priority.choices,
        default=Priority.MIDDLE,
        verbose_name="Priority",
    )
    category = models.ForeignKey(
        Category,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="tasks",
        verbose_name="Category",
    )

    search_vector = models.GeneratedField(
        expression=SearchVector("title", weight="A", config="russian")
        + SearchVector("body", weight="B", config="russian"),
        output_field=SearchVectorField(),
        db_persist=True,
        verbose_name="Search vector",
    )

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Created at")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Updated at")
    completed_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Completed at"
    )

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["-created_at"]),
            GinIndex(fields=["search_vector"], name="task_search_vector_idx"),
        ]

    def __str__(self):
        return self.title
