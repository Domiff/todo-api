# Squashed todo migrations 0001–0015 (no auth_user).

import django.contrib.postgres.indexes
import django.contrib.postgres.search
import django.db.models.deletion
from django.db import migrations, models

CATEGORIES = [
    ("work", "Work"),
    ("study", "Study"),
    ("personal", "Personal"),
    ("home", "Home"),
    ("shopping", "Shopping"),
    ("health", "Health"),
    ("finance", "Finance"),
    ("other", "Other"),
]


def create_categories(apps, schema_editor):
    Category = apps.get_model("todo", "Category")
    for slug, name in CATEGORIES:
        Category.objects.get_or_create(slug=slug, defaults={"name": name})


class Migration(migrations.Migration):
    replaces = [
        ("todo", "0001_initial"),
        ("todo", "0002_alter_category_options_remove_category_urgency"),
        ("todo", "0003_category_user_alter_task_creator_and_more"),
        ("todo", "0004_alter_category_unique_together_category_urgency_and_more"),
        ("todo", "0005_remove_category_title"),
        ("todo", "0006_alter_category_urgency"),
        ("todo", "0007_alter_category_urgency"),
        ("todo", "0008_alter_category_urgency"),
        ("todo", "0009_alter_category_urgency"),
        ("todo", "0010_alter_task_options_alter_task_category_and_more"),
        ("todo", "0011_task_priority"),
        ("todo", "0012_category_slug_name"),
        ("todo", "0013_task_completed_at"),
        ("todo", "0014_task_search_vector"),
        ("todo", "0015_alter_task_body_alter_task_completed_and_more"),
    ]

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Category",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "slug",
                    models.SlugField(max_length=50, unique=True, verbose_name="Slug"),
                ),
                (
                    "name",
                    models.CharField(max_length=50, verbose_name="Name"),
                ),
            ],
            options={
                "ordering": ["id"],
                "verbose_name": "Category",
                "verbose_name_plural": "Categories",
            },
        ),
        migrations.CreateModel(
            name="Task",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("creator", models.IntegerField(verbose_name="Creator")),
                ("title", models.CharField(max_length=200, verbose_name="Title")),
                ("body", models.TextField(verbose_name="Body")),
                (
                    "completed",
                    models.BooleanField(default=False, verbose_name="Completed"),
                ),
                ("deadline", models.DateTimeField(verbose_name="Deadline")),
                (
                    "priority",
                    models.PositiveSmallIntegerField(
                        choices=[(1, "Low"), (2, "Middle"), (3, "High")],
                        default=2,
                        verbose_name="Priority",
                    ),
                ),
                (
                    "search_vector",
                    models.GeneratedField(
                        db_persist=True,
                        expression=django.contrib.postgres.search.CombinedSearchVector(
                            django.contrib.postgres.search.SearchVector(
                                "title", config="russian", weight="A"
                            ),
                            "||",
                            django.contrib.postgres.search.SearchVector(
                                "body", config="russian", weight="B"
                            ),
                            django.contrib.postgres.search.SearchConfig("russian"),
                        ),
                        output_field=django.contrib.postgres.search.SearchVectorField(),
                        verbose_name="Search vector",
                    ),
                ),
                (
                    "created_at",
                    models.DateTimeField(
                        auto_now_add=True, verbose_name="Created at"
                    ),
                ),
                (
                    "updated_at",
                    models.DateTimeField(auto_now=True, verbose_name="Updated at"),
                ),
                (
                    "completed_at",
                    models.DateTimeField(
                        blank=True, null=True, verbose_name="Completed at"
                    ),
                ),
                (
                    "category",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="tasks",
                        to="todo.category",
                        verbose_name="Category",
                    ),
                ),
            ],
            options={
                "ordering": ["-updated_at"],
            },
        ),
        migrations.AddIndex(
            model_name="task",
            index=models.Index(
                fields=["-created_at"], name="todo_task_created_c277a7_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="task",
            index=django.contrib.postgres.indexes.GinIndex(
                fields=["search_vector"], name="task_search_vector_idx"
            ),
        ),
        migrations.RunPython(create_categories, migrations.RunPython.noop),
        migrations.RunSQL(
            sql="""
            DO $$
            BEGIN
                IF EXISTS (
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_schema = current_schema()
                      AND table_name = 'todo_task'
                      AND column_name = 'creator_id'
                )
                AND NOT EXISTS (
                    SELECT 1
                    FROM information_schema.columns
                    WHERE table_schema = current_schema()
                      AND table_name = 'todo_task'
                      AND column_name = 'creator'
                ) THEN
                    ALTER TABLE todo_task RENAME COLUMN creator_id TO creator;
                END IF;
            END $$;
            ALTER TABLE todo_task
            DROP CONSTRAINT IF EXISTS todo_task_creator_id_fkey;
            DROP TABLE IF EXISTS profiles CASCADE;
            """,
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
