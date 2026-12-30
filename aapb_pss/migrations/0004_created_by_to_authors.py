from django.db import migrations

TITLE_MAX_LENGTH = 200


def split_author(created_by):
    """'Name, Title, Affiliation' -> ('Name', 'Title, Affiliation')"""
    name, _, title = created_by.partition(',')
    return name.strip(), ' '.join(title.split())[:TITLE_MAX_LENGTH]


def created_by_to_authors(apps, schema_editor):
    PrimarySourceSet = apps.get_model('aapb_pss', 'AAPBPrimarySourceSet')
    Author = apps.get_model('authors', 'Author')
    AuthorsOrderable = apps.get_model('authors', 'AAPBPssAuthorsOrderable')

    for page in PrimarySourceSet.objects.exclude(created_by=''):
        name, title = split_author(page.created_by)
        if not name:
            continue
        author = Author.objects.filter(name=name).first()
        if author is None:
            author = Author.objects.create(name=name, title=title)
        AuthorsOrderable.objects.get_or_create(page=page, author=author)


def authors_to_created_by(apps, schema_editor):
    PrimarySourceSet = apps.get_model('aapb_pss', 'AAPBPrimarySourceSet')
    AuthorsOrderable = apps.get_model('authors', 'AAPBPssAuthorsOrderable')

    for page in PrimarySourceSet.objects.all():
        orderable = (
            AuthorsOrderable.objects.filter(page=page)
            .select_related('author')
            .order_by('sort_order', 'pk')
            .first()
        )
        if orderable:
            author = orderable.author
            page.created_by = ', '.join(filter(None, [author.name, author.title]))
            page.save(update_fields=['created_by'])


class Migration(migrations.Migration):

    dependencies = [
        ('aapb_pss', '0003_pdf_document'),
        ('authors', '0007_aapbpssauthorsorderable'),
    ]

    operations = [
        migrations.RunPython(created_by_to_authors, authors_to_created_by),
        migrations.RemoveField(
            model_name='aapbprimarysourceset',
            name='created_by',
        ),
    ]
